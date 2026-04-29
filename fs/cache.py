"""
FS模块Redis缓存管理器
提供分类、标签、筛选器选项、文件元数据等缓存功能
"""

import json
import logging
from functools import wraps
from django.core.cache import cache, caches
from django.db.models import Count
from django.utils import timezone
from datetime import timedelta

from .models import FileAppertain, FileInfo, FileRelationship

logger = logging.getLogger('django')

# 缓存版本号 - 用于避免序列化格式冲突
CACHE_VERSION = 'v2.0'

# 缓存键前缀常量
CACHE_KEY_PREFIX = {
    'categories': f'{CACHE_VERSION}:categories',
    'tags': f'{CACHE_VERSION}:tags',
    'category_tree': f'{CACHE_VERSION}:category_tree',
    'tag_tree': f'{CACHE_VERSION}:tag_tree',
    'filter_options': f'{CACHE_VERSION}:filter_options',
    'file_list': f'{CACHE_VERSION}:file_list',
    'file_metadata': f'{CACHE_VERSION}:file_metadata',
    'category_file_count': f'{CACHE_VERSION}:category_file_count',
    'tag_file_count': f'{CACHE_VERSION}:tag_file_count',
}

# 缓存过期时间（秒）
CACHE_TIMEOUTS = {
    'categories': 1800,  # 分类列表缓存30分钟
    'tags': 1800,        # 标签列表缓存30分钟
    'category_tree': 1800,  # 分类树缓存30分钟
    'tag_tree': 1800,      # 标签树缓存30分钟
    'filter_options': 600,  # 筛选器选项缓存10分钟
    'file_list': 3600,     # 文件列表缓存1小时（预热后可持续提供分页访问）
    'file_metadata': 1800, # 文件元数据缓存30分钟
    'category_file_count': 600,  # 分类文件数缓存10分钟
    'tag_file_count': 600,      # 标签文件数缓存10分钟
}


class FSCacheManager:
    """FS模块缓存管理器"""

    @staticmethod
    def get_cache_key(prefix, *args, **kwargs):
        """生成缓存键"""
        key_parts = [CACHE_KEY_PREFIX[prefix]]
        key_parts.extend(str(arg) for arg in args)

        # 添加查询参数到键中（用于区分不同的查询条件）
        for k, v in sorted(kwargs.items()):
            if v is not None and v != '':
                key_parts.append(f"{k}={v}")

        return ':'.join(key_parts)

    @staticmethod
    def get_cache(cache_alias='default'):
        """获取指定的缓存实例"""
        return caches[cache_alias]

    @staticmethod
    def clear_cache_pattern(pattern):
        """根据模式清除缓存（需要Redis支持）"""
        try:
            redis_cache = cache
            if hasattr(redis_cache, '_cache'):
                redis_client = redis_cache._cache.get_client()
                # 使用SCAN命令查找匹配的键
                keys_to_delete = []
                cursor = 0
                while True:
                    cursor, keys = redis_client.scan(cursor, match=f"*{pattern}*", count=100)
                    keys_to_delete.extend(keys)
                    if cursor == 0:
                        break

                if keys_to_delete:
                    redis_client.delete(*keys_to_delete)
                    logger.info(f"清除了 {len(keys_to_delete)} 个匹配模式 '{pattern}' 的缓存键")
        except Exception as e:
            logger.warning(f"清除缓存模式失败: {e}")

    @staticmethod
    def invalidate_fs_cache():
        """清除所有FS相关的缓存"""
        FSCacheManager.clear_cache_pattern('fs_cache')
        FSCacheManager.clear_cache_pattern('fs_metadata')
        FSCacheManager.clear_cache_pattern('fs_filters')
        logger.info("已清除所有FS模块缓存")

    @staticmethod
    def invalidate_all_versions():
        """清除所有版本的FS缓存（包括旧版本）"""
        patterns_to_clear = [
            'fs_cache', 'fs_metadata', 'fs_filters',  # 新版本前缀
            'categories', 'tags', 'category_tree', 'tag_tree',  # 旧版本无前缀
            'filter_options', 'file_list', 'file_metadata',  # 可能存在的其他格式
            'category_file_count', 'tag_file_count'  # 文件计数缓存
        ]

        for pattern in patterns_to_clear:
            FSCacheManager.clear_cache_pattern(pattern)

        # 清理所有缓存后端
        from django.core.cache import caches
        cache_backends = ['default', 'file_metadata', 'filter_options']
        for backend in cache_backends:
            try:
                cache = caches[backend]
                cache.clear()
                logger.info(f"已清理缓存后端: {backend}")
            except Exception as e:
                logger.warning(f"清理缓存后端失败 {backend}: {e}")

        logger.info("已清除所有版本的FS缓存")

    @staticmethod
    def health_check():
        """缓存健康检查"""
        issues = []

        # 检查缓存连接
        try:
            cache = FSCacheManager.get_cache('default')
            test_key = f"{CACHE_VERSION}:health_check_test"
            test_value = {"test": "ok", "timestamp": "2025-12-25"}

            # 写入测试数据
            cache.set(test_key, test_value, 60)

            # 读取测试数据
            retrieved = cache.get(test_key)

            if retrieved != test_value:
                issues.append(f"缓存读写不一致: 期望 {test_value}, 实际 {retrieved}")

            # 清理测试数据
            cache.delete(test_key)

        except Exception as e:
            issues.append(f"缓存连接失败: {e}")

        # 检查序列化函数
        try:
            from .models import FileAppertain
            # 创建测试对象
            test_obj = type('TestObj', (), {
                'id': 999,
                'name': 'test_category',
                'flag': 'C',
                'description': 'Test category',
                'parent_id': None,
                'sort_order': 0,
                'file_count': 5
            })()

            # 测试序列化
            serialized = serialize_appertains([test_obj])
            deserialized = deserialize_appertains(serialized)

            if not deserialized or len(deserialized) != 1:
                issues.append("序列化长度不匹配")
            elif deserialized[0].name != 'test_category':
                issues.append("序列化数据不一致")

        except Exception as e:
            issues.append(f"序列化测试失败: {e}")

        return issues

    @staticmethod
    def invalidate_categories_cache():
        """清除分类相关的缓存"""
        patterns = ['categories', 'category_tree', 'category_file_count']
        for pattern in patterns:
            FSCacheManager.clear_cache_pattern(pattern)

    @staticmethod
    def invalidate_tags_cache():
        """清除标签相关的缓存"""
        patterns = ['tags', 'tag_tree', 'tag_file_count']
        for pattern in patterns:
            FSCacheManager.clear_cache_pattern(pattern)

    @staticmethod
    def invalidate_filters_cache():
        """清除筛选器选项缓存"""
        FSCacheManager.clear_cache_pattern('filter_options')

    @staticmethod
    def invalidate_file_list_cache():
        """清除文件列表缓存"""
        FSCacheManager.clear_cache_pattern('file_list')

    @staticmethod
    def invalidate_file_metadata_cache(file_id=None):
        """清除文件元数据缓存"""
        if file_id:
            cache_key = FSCacheManager.get_cache_key('file_metadata', file_id)
            cache.delete(cache_key)
        else:
            FSCacheManager.clear_cache_pattern('file_metadata')


def serialize_appertains(appertains):
    """将 FileAppertain 对象序列化为字典列表"""
    serialized = []
    for item in appertains:
        item_dict = {
            'id': item.id,
            'name': item.name,
            'flag': item.flag,
            'description': getattr(item, 'description', ''),
            'parent_id': getattr(item, 'parent_id', None),
            'sort_order': getattr(item, 'sort_order', 0),
            'file_count': getattr(item, 'file_count', 0),
        }

        # 处理时间字段（如果存在）
        if hasattr(item, 'created_time') and item.created_time:
            item_dict['created_time'] = item.created_time.isoformat()
        if hasattr(item, 'updated_time') and item.updated_time:
            item_dict['updated_time'] = item.updated_time.isoformat()

        serialized.append(item_dict)

    return serialized

def deserialize_appertains(data):
    """将字典列表反序列化为类似 FileAppertain 对象的列表"""
    if not data:
        return []

    # 创建一个简单的对象类来模拟 FileAppertain
    class CachedAppertain:
        def __init__(self, data_dict):
            self.id = data_dict['id']
            self.name = data_dict['name']
            self.flag = data_dict['flag']
            self.description = data_dict.get('description', '')
            self.parent_id = data_dict.get('parent_id')
            self.sort_order = data_dict.get('sort_order', 0)
            self.file_count = data_dict.get('file_count', 0)
            self.created_time = data_dict.get('created_time')
            self.updated_time = data_dict.get('updated_time')

        def __str__(self):
            parent_str = f" ({self.parent_id})" if self.parent_id else ""
            flag_str = "分类" if self.flag == "C" else "标签"
            return f"{flag_str}: {self.name}{parent_str}"

    return [CachedAppertain(item) for item in data]

def serialize_tree(tree_data):
    """将树形结构序列化为字典列表"""
    def serialize_node(node):
        return {
            'item': serialize_appertains([node['item']])[0].__dict__,
            'children': [serialize_node(child) for child in node['children']]
        }

    return [serialize_node(node) for node in tree_data]

def deserialize_tree(data):
    """将字典列表反序列化为树形结构"""
    if not data:
        return []

    def deserialize_node(node_data):
        item = deserialize_appertains([node_data['item']])[0]
        children = [deserialize_node(child) for child in node_data['children']]
        return {'item': item, 'children': children}

    return [deserialize_node(node) for node in data]

def cache_categories(timeout=None):
    """分类列表缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('categories')
            timeout_value = timeout or CACHE_TIMEOUTS['categories']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug(f"从缓存获取分类列表: {len(cached_data)} 个分类")
                return deserialize_appertains(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                serialized_data = serialize_appertains(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug(f"缓存分类列表: {len(result)} 个分类")

            return result
        return wrapper
    return decorator


def cache_tags(timeout=None):
    """标签列表缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('tags')
            timeout_value = timeout or CACHE_TIMEOUTS['tags']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug(f"从缓存获取标签列表: {len(cached_data)} 个标签")
                return deserialize_appertains(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                serialized_data = serialize_appertains(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug(f"缓存标签列表: {len(result)} 个标签")

            return result
        return wrapper
    return decorator


def cache_category_tree(timeout=None):
    """分类树缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('category_tree')
            timeout_value = timeout or CACHE_TIMEOUTS['category_tree']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取分类树")
                return deserialize_tree(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                serialized_data = serialize_tree(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug("缓存分类树")

            return result
        return wrapper
    return decorator


def cache_tag_tree(timeout=None):
    """标签树缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('tag_tree')
            timeout_value = timeout or CACHE_TIMEOUTS['tag_tree']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取标签树")
                return deserialize_tree(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                serialized_data = serialize_tree(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug("缓存标签树")

            return result
        return wrapper
    return decorator


def cache_category_file_count(timeout=None):
    """分类文件数量缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('category_file_count')
            timeout_value = timeout or CACHE_TIMEOUTS['category_file_count']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取分类文件数量")
                return deserialize_appertains(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                serialized_data = serialize_appertains(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug("缓存分类文件数量")

            return result
        return wrapper
    return decorator


def cache_tag_file_count(timeout=None):
    """标签文件数量缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('tag_file_count')
            timeout_value = timeout or CACHE_TIMEOUTS['tag_file_count']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取标签文件数量")
                return deserialize_appertains(cached_data)

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果（序列化为字典）
            if result:
                serialized_data = serialize_appertains(result)
                cache.set(cache_key, serialized_data, timeout_value)
                logger.debug("缓存标签文件数量")

            return result
        return wrapper
    return decorator


def cache_filter_options(timeout=None):
    """筛选器选项缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 生成包含查询参数的缓存键
            cache_key = FSCacheManager.get_cache_key('filter_options', **kwargs)
            timeout_value = timeout or CACHE_TIMEOUTS['filter_options']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取筛选器选项")
                return cached_data

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                cache.set(cache_key, result, timeout_value)
                logger.debug("缓存筛选器选项")

            return result
        return wrapper
    return decorator


def cache_file_list(timeout=None):
    """文件列表缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 生成包含查询参数的缓存键
            cache_key = FSCacheManager.get_cache_key('file_list', **kwargs)
            timeout_value = timeout or CACHE_TIMEOUTS['file_list']

            # 尝试从缓存获取
            cached_data = cache.get(cache_key)
            if cached_data is not None:
                logger.debug("从缓存获取文件列表")
                return cached_data

            # 缓存未命中，执行原函数
            result = func(*args, **kwargs)

            # 缓存结果
            if result:
                cache.set(cache_key, result, timeout_value)
                logger.debug("缓存文件列表")

            return result
        return wrapper
    return decorator


def cache_file_metadata(timeout=None):
    """文件元数据缓存装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(file_id, *args, **kwargs):
            cache_key = FSCacheManager.get_cache_key('file_metadata', file_id)
            timeout_value = timeout or CACHE_TIMEOUTS['file_metadata']

            # 获取文件元数据的专用缓存
            metadata_cache = FSCacheManager.get_cache('file_metadata')

            # 尝试从缓存获取
            cached_data = metadata_cache.get(cache_key)
            if cached_data is not None:
                logger.debug(f"从缓存获取文件元数据: file_id={file_id}")
                return cached_data

            # 缓存未命中，执行原函数
            result = func(file_id, *args, **kwargs)

            # 缓存结果
            if result:
                metadata_cache.set(cache_key, result, timeout_value)
                logger.debug(f"缓存文件元数据: file_id={file_id}")

            return result
        return wrapper
    return decorator


# 缓存预热和维护函数
class FSCacheWarmer:
    """缓存预热器"""

    @staticmethod
    def warm_categories_cache():
        """预热分类相关缓存"""
        try:
            # 获取所有分类（同时计算该分类下文件数量）
            categories = FileAppertain.objects.filter(flag='C').annotate(
                file_count=Count('file_relationships')
            ).order_by('sort_order', 'name')

            # 构建树形结构
            def build_tree(items):
                item_dict = {item.id: {'item': item, 'children': []} for item in items}
                root_items = []
                for item in items:
                    if item.parent_id:
                        if item.parent_id in item_dict:
                            item_dict[item.parent_id]['children'].append(item_dict[item.id])
                    else:
                        root_items.append(item_dict[item.id])
                return root_items

            category_list = list(categories)
            category_tree = build_tree(category_list)

            # 缓存结果（序列化）
            serialized_categories = serialize_appertains(category_list)
            serialized_tree = serialize_tree(category_tree)
            cache.set(FSCacheManager.get_cache_key('categories'), serialized_categories, CACHE_TIMEOUTS['categories'])
            cache.set(FSCacheManager.get_cache_key('category_tree'), serialized_tree, CACHE_TIMEOUTS['category_tree'])

            logger.info(f"预热分类缓存完成: {len(category_list)} 个分类")

        except Exception as e:
            logger.error(f"预热分类缓存失败: {e}")

    @staticmethod
    def warm_tags_cache():
        """预热标签相关缓存"""
        try:
            # 获取所有标签（同时计算该标签下文件数量）
            tags = FileAppertain.objects.filter(flag='T').annotate(
                file_count=Count('file_relationships')
            ).order_by('sort_order', 'name')

            # 构建树形结构
            def build_tree(items):
                item_dict = {item.id: {'item': item, 'children': []} for item in items}
                root_items = []
                for item in items:
                    if item.parent_id:
                        if item.parent_id in item_dict:
                            item_dict[item.parent_id]['children'].append(item_dict[item.id])
                    else:
                        root_items.append(item_dict[item.id])
                return root_items

            tag_list = list(tags)
            tag_tree = build_tree(tag_list)

            # 缓存结果（序列化）
            serialized_tags = serialize_appertains(tag_list)
            serialized_tree = serialize_tree(tag_tree)
            cache.set(FSCacheManager.get_cache_key('tags'), serialized_tags, CACHE_TIMEOUTS['tags'])
            cache.set(FSCacheManager.get_cache_key('tag_tree'), serialized_tree, CACHE_TIMEOUTS['tag_tree'])

            logger.info(f"预热标签缓存完成: {len(tag_list)} 个标签")

        except Exception as e:
            logger.error(f"预热标签缓存失败: {e}")

    @staticmethod
    def warm_filter_options_cache():
        """预热筛选器选项缓存"""
        try:
            # 构建基础查询集
            base_queryset = FileInfo.objects.filter(status='enable')

            # 获取各种筛选选项
            level_options = base_queryset.values_list('level', flat=True).distinct().order_by('level')
            author_options = base_queryset.exclude(author__isnull=True).exclude(author='').values_list('author', flat=True).distinct().order_by('author')
            album_options = base_queryset.exclude(album__isnull=True).exclude(album='').values_list('album', flat=True).distinct().order_by('album')
            subject_options = base_queryset.exclude(subject__isnull=True).exclude(subject='').values_list('subject', flat=True).distinct().order_by('subject')
            type_options = base_queryset.values_list('type', flat=True).distinct().order_by('type')

            # 构建返回数据
            level_data = [{'value': level, 'label': dict(FileInfo.LEVEL_CHOICES).get(level, level)}
                         for level in level_options if level]
            author_data = [{'value': author, 'label': author} for author in author_options]
            album_data = [{'value': album, 'label': album} for album in album_options]
            subject_data = [{'value': subject, 'label': subject} for subject in subject_options]

            # 对文件类型进行分组
            image_types = ['jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp', 'svg', 'ico', 'tiff', 'tif']
            video_types = ['mp4', 'avi', 'mov', 'wmv', 'flv', 'mkv', 'webm', 'm4v', '3gp', 'rmvb', 'rm']
            audio_types = ['mp3', 'wav', 'flac', 'aac', 'ogg', 'wma', 'm4a']
            document_types = ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt', 'rtf', 'odt', 'ods', 'odp']
            archive_types = ['zip', 'rar', '7z', 'tar', 'gz', 'bz2', 'xz', 'iso', 'dmg']
            code_types = ['js', 'html', 'css', 'py', 'java', 'cpp', 'c', 'php', 'rb', 'go', 'rs', 'ts', 'jsx', 'tsx', 'json', 'xml', 'yaml', 'yml']

            type_data = []
            image_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in image_types]
            if image_data:
                type_data.append({'label': '图片', 'options': image_data})

            video_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in video_types]
            if video_data:
                type_data.append({'label': '视频', 'options': video_data})

            audio_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in audio_types]
            if audio_data:
                type_data.append({'label': '音频', 'options': audio_data})

            document_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in document_types]
            if document_data:
                type_data.append({'label': '文档', 'options': document_data})

            archive_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in archive_types]
            if archive_data:
                type_data.append({'label': '压缩', 'options': archive_data})

            code_data = [{'value': t, 'label': t.upper()} for t in type_options if t.lower() in code_types]
            if code_data:
                type_data.append({'label': '代码', 'options': code_data})

            other_types = [t for t in type_options if t.lower() not in image_types + video_types + audio_types + document_types + archive_types + code_types and t]
            other_data = [{'value': t, 'label': t.upper()} for t in other_types]
            if other_data:
                type_data.append({'label': '其他', 'options': other_data})

            status_data = [
                {'value': 'enable', 'label': '正常'},
                {'value': 'deleted', 'label': '已删除'}
            ]

            data = {
                'level': level_data,
                'author': author_data,
                'album': album_data,
                'subject': subject_data,
                'type': type_data,
                'status': status_data
            }

            # 缓存结果
            cache.set(FSCacheManager.get_cache_key('filter_options'), data, CACHE_TIMEOUTS['filter_options'])

            logger.info("预热筛选器选项缓存完成")

        except Exception as e:
            logger.error(f"预热筛选器选项缓存失败: {e}")

    @staticmethod
    def warm_all_cache():
        """预热所有缓存"""
        logger.info("开始预热FS模块缓存...")
        FSCacheWarmer.warm_categories_cache()
        FSCacheWarmer.warm_tags_cache()
        FSCacheWarmer.warm_filter_options_cache()
        logger.info("FS模块缓存预热完成")
