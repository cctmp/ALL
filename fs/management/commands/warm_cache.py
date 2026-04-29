"""
FS模块缓存预热管理命令
用于预热Redis缓存，提高系统性能
"""

from django.core.management.base import BaseCommand
from fs.cache import FSCacheWarmer


class Command(BaseCommand):
    help = '预热FS模块的Redis缓存'

    def add_arguments(self, parser):
        parser.add_argument(
            '--cache-type',
            choices=['all', 'categories', 'tags', 'filters'],
            default='all',
            help='指定要预热的缓存类型 (默认: all)',
        )

    def handle(self, *args, **options):
        cache_type = options['cache_type']

        self.stdout.write(
            self.style.SUCCESS(f'开始预热FS模块缓存 (类型: {cache_type})')
        )

        try:
            if cache_type in ['all', 'categories']:
                self.stdout.write('预热分类缓存...')
                FSCacheWarmer.warm_categories_cache()
                self.stdout.write(
                    self.style.SUCCESS('分类缓存预热完成')
                )

            if cache_type in ['all', 'tags']:
                self.stdout.write('预热标签缓存...')
                FSCacheWarmer.warm_tags_cache()
                self.stdout.write(
                    self.style.SUCCESS('标签缓存预热完成')
                )

            if cache_type in ['all', 'filters']:
                self.stdout.write('预热筛选器选项缓存...')
                FSCacheWarmer.warm_filter_options_cache()
                self.stdout.write(
                    self.style.SUCCESS('筛选器选项缓存预热完成')
                )

            self.stdout.write(
                self.style.SUCCESS('FS模块缓存预热完成！')
            )

        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'缓存预热失败: {str(e)}')
            )
            return 1

        return 0
