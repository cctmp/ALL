let currentPage = 1;
let pageSize = 20;
let totalPages = 1;
let currentView = 'grid';
let searchTimeout = null;
let currentCategoryId = null;
let currentTagId = null;
let masonryInstance = null;
let packeryInstance = null;

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    loadCategories();
    loadFilterOptions();
    loadFiles();
});

// 加载分类数据并填充分类筛选器
async function loadCategories() {
    try {
        const response = await fetch('/fs/api/ct/?flag=C');
        const result = await response.json();

        if (result.success) {
            const categoryFilter = document.getElementById('categoryFilter');
            const categories = result.data;

            // 清空现有选项（保留"全部"选项）
            categoryFilter.innerHTML = '<option value="">全部</option>';

            // 添加分类选项
            categories.forEach(category => {
                const option = document.createElement('option');
                option.value = category.id;
                option.textContent = `${category.name} (${category.file_count})`;
                categoryFilter.appendChild(option);
            });
        } else {
            console.error('加载分类数据失败:', result.message);
        }
    } catch (error) {
        console.error('加载分类数据失败:', error);
    }
}

// 加载筛选器选项数据，支持级联筛选
async function loadFilterOptions() {
    try {
        // 获取当前选择的筛选条件
        const category = document.getElementById('categoryFilter').value;
        const album = document.getElementById('albumFilter').value;
        const subject = document.getElementById('subjectFilter').value;
        const author = document.getElementById('authorFilter').value;
        const level = document.getElementById('levelFilter').value;
        const type = document.getElementById('typeFilter').value;
        const status = document.getElementById('statusFilter').value;

        // 构建查询参数
        const params = new URLSearchParams();
        if (category) params.append('category_id', category);
        if (album) params.append('album', album);
        if (subject) params.append('subject', subject);
        if (author) params.append('author', author);
        if (level) params.append('level', level);
        if (type) params.append('type', type);
        if (status && status !== 'all') params.append('status', status);

        const response = await fetch(`/fs/api/filter-options/?${params}`);
        const result = await response.json();

        if (result.success) {
            const data = result.data;

            // 填充分级筛选器
            populateSelect('levelFilter', data.level, '全部');

            // 填充作者筛选器
            populateSelect('authorFilter', data.author, '全部');

            // 填充专辑筛选器
            populateSelect('albumFilter', data.album, '全部');

            // 填充主题筛选器
            populateSelect('subjectFilter', data.subject, '全部');

            // 填充类型筛选器
            populateGroupedSelect('typeFilter', data.type, '全部');

            // 填充状态筛选器
            populateSelect('statusFilter', data.status, '全部');
        } else {
            console.error('加载筛选器选项失败:', result.message);
        }
    } catch (error) {
        console.error('加载筛选器选项失败:', error);
    }
}

// 填充普通下拉框
function populateSelect(selectId, options, defaultLabel = '全部') {
    const select = document.getElementById(selectId);
    if (!select) return;

    // 保存当前选中的值
    const currentValue = select.value;

    // 清空现有选项
    select.innerHTML = '';

    // 添加默认选项
    const defaultOption = document.createElement('option');
    defaultOption.value = '';
    defaultOption.textContent = defaultLabel;
    select.appendChild(defaultOption);

    // 添加数据选项
    options.forEach(option => {
        const optionElement = document.createElement('option');
        optionElement.value = option.value;
        optionElement.textContent = option.label;
        select.appendChild(optionElement);
    });

    // 恢复选中状态
    if (currentValue && Array.from(select.options).some(option => option.value === currentValue)) {
        select.value = currentValue;
    }
}

// 填充分组下拉框（用于文件类型）
function populateGroupedSelect(selectId, groups, defaultLabel = '全部') {
    const select = document.getElementById(selectId);
    if (!select) return;

    // 保存当前选中的值
    const currentValue = select.value;

    // 清空现有选项
    select.innerHTML = '';

    // 添加默认选项
    const defaultOption = document.createElement('option');
    defaultOption.value = '';
    defaultOption.textContent = defaultLabel;
    select.appendChild(defaultOption);

    // 添加分组选项
    groups.forEach(group => {
        const optgroup = document.createElement('optgroup');
        optgroup.label = group.label;

        group.options.forEach(option => {
            const optionElement = document.createElement('option');
            optionElement.value = option.value;
            optionElement.textContent = option.label;
            optgroup.appendChild(optionElement);
        });

        select.appendChild(optgroup);
    });

    // 恢复选中状态
    if (currentValue && Array.from(select.options).some(option => option.value === currentValue)) {
        select.value = currentValue;
    }
}

// 切换视图
function switchView(view) {
    currentView = view;
    document.querySelectorAll('.view-btn').forEach(btn => btn.classList.remove('active'));
    event.target.classList.add('active');

    const gridView = document.getElementById('gridView');
    const masonryView = document.getElementById('masonryView');

    if (view === 'grid') {
        gridView.classList.add('active');
        masonryView.classList.remove('active');
        // 销毁Masonry实例
        if (masonryInstance) {
            masonryInstance.destroy();
            masonryInstance = null;
        }
        if (packeryInstance) {
            packeryInstance.destroy();
            packeryInstance = null;
        }
    } else {
        gridView.classList.remove('active');
        masonryView.classList.add('active');
        // 初始化Masonry
        initMasonry();
    }

    // 重新渲染当前视图
    if (window.fileList) {
        renderFiles();
    }
}

// 筛选器变化处理函数
function onFilterChange() {
    // 重新加载筛选器选项（级联）
    loadFilterOptions();
    // 重新加载文件列表
    loadFiles();
}

// 初始化Masonry
function initMasonry() {
    const masonryView = document.getElementById('masonryView');

    // 销毁现有实例
    if (masonryInstance) {
        masonryInstance.destroy();
    }
    if (packeryInstance) {
        packeryInstance.destroy();
    }

    // 初始化Masonry
    masonryInstance = new Masonry(masonryView, {
        itemSelector: '.masonry-item',
        columnWidth: '.masonry-item',
        percentPosition: true,
        gutter: 15,
        fitWidth: true
    });

    // 初始化Packery用于拖拽
    packeryInstance = new Packery(masonryView, {
        itemSelector: '.masonry-item',
        columnWidth: '.masonry-item',
        percentPosition: true,
        gutter: 15
    });

    // 重新布局
    masonryInstance.layout();
    packeryInstance.layout();
}

// 防抖搜索
function debounceSearch() {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
        currentPage = 1;
        loadFiles();
    }, 500);
}

// 加载文件列表
async function loadFiles() {
    try {
        const search = document.getElementById('searchInput').value;
        const type = document.getElementById('typeFilter').value;
        const level = document.getElementById('levelFilter').value;
        const category = document.getElementById('categoryFilter').value;
        const author = document.getElementById('authorFilter').value;
        const album = document.getElementById('albumFilter').value;
        const subject = document.getElementById('subjectFilter').value;
        const status = document.getElementById('statusFilter').value;

        const params = new URLSearchParams({
            page: currentPage,
            page_size: pageSize,
        });

        // 只有当不是"全部"时才添加status参数
        if (status && status !== 'all') {
            params.append('status', status);
        }
        if (search) params.append('search', search);
        if (type) params.append('type', type);
        if (level) params.append('level', level);
        // 优先使用筛选器的category，如果没有则使用页面级别的category/tag筛选
        if (category) {
            params.append('category_id', category);
        } else {
            if (currentCategoryId) params.append('category_id', currentCategoryId);
            if (currentTagId) params.append('tag_id', currentTagId);
        }
        if (author) params.append('author', author);
        if (album) params.append('album', album);
        if (subject) params.append('subject', subject);

        const response = await fetch(`/fs/api/files/?${params}`);
        const result = await response.json();

        if (result.success) {
            window.fileList = result.data.files;
            totalPages = result.data.total_pages;
            renderFiles();
            renderPagination();
        } else {
            showToast('加载文件列表失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('加载文件列表失败:', error);
        showToast('加载文件列表失败', 'error');
    }
}

// 渲染文件列表
function renderFiles() {
    const gridView = document.getElementById('gridView');
    const masonryView = document.getElementById('masonryView');

    if (!window.fileList || window.fileList.length === 0) {
        const emptyHtml = `
            <div class="empty-state">
                <div class="empty-state-icon">📁</div>
                <div>没有找到文件</div>
            </div>
        `;
        gridView.innerHTML = emptyHtml;
        masonryView.innerHTML = emptyHtml;
        return;
    }

    // 渲染网格视图（完整信息）
    let gridHtml = '';
    for (const file of window.fileList) {
        let thumbnailUrl;
        if (file.thumbnail_addr) {
            // 有缩略图，使用缩略图
            thumbnailUrl = `/fs/api/files/thumbnail/?id=${file.id}`;
        } else if (file.mime && file.mime.startsWith('image/')) {
            // 没有缩略图但文件是图片，使用原图
            thumbnailUrl = `/fs/api/files/content/?id=${file.id}`;
        } else {
            // 非图片文件使用默认占位图
            thumbnailUrl = '/static/fs/images/no-thumbnail.png';
        }

        const fileSize = formatFileSize(file.size);
        const uploadTime = new Date(file.created_time).toLocaleString();

        gridHtml += `
            <div class="card-item ${file.status === 'deleted' ? 'deleted' : ''}" data-id="${file.id}">
                <img class="card-thumb" src="${thumbnailUrl}" alt="${file.name}" loading="lazy" onerror="this.src='/static/fs/images/no-thumbnail.png'">
                <div class="card-content">
                    <div class="card-name" title="${file.name}">${file.name}</div>
                    <div class="card-meta">
                        <div class="card-meta-item">
                            <span class="card-meta-label">大小:</span>
                            <span class="card-meta-value">${fileSize}</span>
                        </div>
                        <div class="card-meta-item">
                            <span class="card-meta-label">类型:</span>
                            <span class="card-meta-value">${file.type.toUpperCase()}</span>
                        </div>
                        <div class="card-meta-item">
                            <span class="card-meta-label">上传时间:</span>
                            <span class="card-meta-value">${uploadTime}</span>
                        </div>
                        ${file.author ? `
                        <div class="card-meta-item">
                            <span class="card-meta-label">作者:</span>
                            <span class="card-meta-value">${file.author}</span>
                        </div>
                        ` : ''}
                        ${file.album ? `
                        <div class="card-meta-item">
                            <span class="card-meta-label">专辑:</span>
                            <span class="card-meta-value">${file.album}</span>
                        </div>
                        ` : ''}
                    </div>
                    <div class="card-actions">
                        <button class="btn btn-view" onclick="viewFile(${file.id})" title="查看">查看</button>
                        <button class="btn btn-edit" onclick="editFile(${file.id})" title="编辑">编辑</button>
                        <button class="btn ${file.thumbnail_addr ? 'btn-thumb' : 'btn-thumb'}" onclick="generateThumbnail(${file.id})" title="生成缩略图">
                            ${file.thumbnail_addr ? '✓' : '缩略图'}
                        </button>
                        <button class="btn ${file.hls_addr ? 'btn-hls has-hls' : 'btn-hls'}" onclick="convertHLS(${file.id})" title="转换为HLS">
                            ${file.hls_addr ? '✓' : 'HLS'}
                        </button>
                        <button class="btn btn-delete" onclick="deleteFile(${file.id})" title="删除">删除</button>
                    </div>
                </div>
            </div>
        `;
    }

    // 渲染瀑布流视图（仅图片）
    let masonryHtml = '';
    for (const file of window.fileList) {
        let mediaUrl;
        let mediaElement = '';

        if (file.thumbnail_addr) {
            // 有缩略图，使用缩略图
            mediaUrl = `/fs/api/files/thumbnail/?id=${file.id}`;
            mediaElement = `<img class="masonry-thumb" src="${mediaUrl}" alt="${file.name}" loading="lazy" onerror="this.src='/static/fs/images/no-thumbnail.png'">`;
        } else if (file.mime && file.mime.startsWith('image/')) {
            // 没有缩略图但文件是图片，使用原图
            mediaUrl = `/fs/api/files/content/?id=${file.id}`;
            mediaElement = `<img class="masonry-thumb" src="${mediaUrl}" alt="${file.name}" loading="lazy" onerror="this.src='/static/fs/images/no-thumbnail.png'">`;
        } else if (file.mime && file.mime.startsWith('video/')) {
            // 视频文件，显示视频缩略图或默认图标
            mediaUrl = '/static/fs/images/video-placeholder.png';
            mediaElement = `<div class="masonry-video-placeholder" style="background-image: url('${mediaUrl}'); background-size: cover; background-position: center;"><span class="video-icon">🎬</span></div>`;
        } else {
            // 其他文件类型使用默认占位图
            mediaUrl = '/static/fs/images/file-placeholder.png';
            mediaElement = `<div class="masonry-file-placeholder" style="background-image: url('${mediaUrl}'); background-size: cover; background-position: center;"><span class="file-type">${file.type.toUpperCase()}</span></div>`;
        }

        masonryHtml += `
            <div class="masonry-item ${file.status === 'deleted' ? 'deleted' : ''}" data-id="${file.id}" onclick="viewFile(${file.id})">
                ${mediaElement}
            </div>
        `;
    }

    gridView.innerHTML = gridHtml;
    masonryView.innerHTML = masonryHtml;

    // 如果是瀑布流视图，重新布局
    if (currentView === 'masonry' && masonryInstance) {
        // 等待图片加载完成后重新布局
        imagesLoaded(masonryView, function() {
            masonryInstance.reloadItems();
            masonryInstance.layout();
            packeryInstance.reloadItems();
            packeryInstance.layout();
        });
    }
}

// 渲染分页
function renderPagination() {
    const pagination = document.getElementById('pagination');
    if (totalPages <= 1) {
        pagination.innerHTML = '';
        return;
    }

    let html = '';

    // 上一页
    html += `<button class="page-btn" onclick="goToPage(${currentPage - 1})" ${currentPage <= 1 ? 'disabled' : ''}>上一页</button>`;

    // 页码
    const startPage = Math.max(1, currentPage - 2);
    const endPage = Math.min(totalPages, currentPage + 2);

    if (startPage > 1) {
        html += `<button class="page-btn" onclick="goToPage(1)">1</button>`;
        if (startPage > 2) {
            html += `<span class="page-btn" style="border: none; background: transparent; cursor: default;">...</span>`;
        }
    }

    for (let i = startPage; i <= endPage; i++) {
        html += `<button class="page-btn ${i === currentPage ? 'active' : ''}" onclick="goToPage(${i})">${i}</button>`;
    }

    if (endPage < totalPages) {
        if (endPage < totalPages - 1) {
            html += `<span class="page-btn" style="border: none; background: transparent; cursor: default;">...</span>`;
        }
        html += `<button class="page-btn" onclick="goToPage(${totalPages})">${totalPages}</button>`;
    }

    // 下一页
    html += `<button class="page-btn" onclick="goToPage(${currentPage + 1})" ${currentPage >= totalPages ? 'disabled' : ''}>下一页</button>`;

    // 跳转到指定页
    html += `
        <div style="display: flex; align-items: center; gap: 5px; margin-left: 10px;">
            <span style="font-size: 14px; color: #666;">跳转到:</span>
            <input type="number" id="gotoPageInput" min="1" max="${totalPages}" value="${currentPage}"
                   style="width: 60px; padding: 5px; border: 1px solid #ddd; border-radius: 4px; text-align: center;">
            <button class="page-btn" onclick="gotoPage()" style="padding: 5px 10px;">跳转</button>
        </div>
    `;

    pagination.innerHTML = html;
}

// 跳转到指定页
function goToPage(page) {
    if (page < 1 || page > totalPages) return;
    currentPage = page;
    loadFiles();
}

// 跳转到输入的页数
function gotoPage() {
    const input = document.getElementById('gotoPageInput');
    const page = parseInt(input.value);
    if (page >= 1 && page <= totalPages) {
        goToPage(page);
    } else {
        showToast('请输入有效的页码', 'error');
    }
}

// 查看文件
async function viewFile(fileId) {
    try {
        const response = await fetch(`/fs/api/files/content/?id=${fileId}`);
        if (response.ok) {
            const contentType = response.headers.get('content-type');
            if (contentType && contentType.startsWith('image/')) {
                // 图片
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                showImageViewer(url);
            } else if (contentType && contentType.startsWith('video/')) {
                // 视频
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                showVideoViewer(url);
            } else {
                // 其他文件，下载
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = '';
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
            }
        } else {
            const result = await response.json();
            showToast('查看文件失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('查看文件失败:', error);
        showToast('查看文件失败', 'error');
    }
}

// 显示图片查看器
function showImageViewer(url) {
    const viewer = document.getElementById('viewerModal');
    const viewerContent = document.getElementById('viewerContent');

    viewerContent.innerHTML = `<img src="${url}" alt="预览图片">`;
    viewer.classList.add('active');
}

// 显示视频查看器
function showVideoViewer(url) {
    const viewer = document.getElementById('viewerModal');
    const viewerContent = document.getElementById('viewerContent');

    viewerContent.innerHTML = `
        <video controls autoplay style="max-width: 100%; max-height: 100%;">
            <source src="${url}" type="video/mp4">
            您的浏览器不支持视频播放。
        </video>
    `;
    viewer.classList.add('active');
}

// 关闭查看器
function closeViewer() {
    const viewer = document.getElementById('viewerModal');
    viewer.classList.remove('active');

    // 清理视频资源
    const video = viewer.querySelector('video');
    if (video) {
        video.pause();
        video.src = '';
    }

    // 清理图片资源
    const img = viewer.querySelector('img');
    if (img && img.src.startsWith('blob:')) {
        URL.revokeObjectURL(img.src);
    }
}

// 编辑文件
function editFile(fileId) {
    // 这里可以实现编辑功能，暂时显示提示
    showToast('编辑功能开发中', 'info');
}

// 生成缩略图
async function generateThumbnail(fileId) {
    try {
        const response = await fetch('/fs/api/files/generate-thumbnail/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ id: fileId })
        });

        const result = await response.json();
        if (result.success) {
            showToast('缩略图生成成功', 'success');
            // 重新加载文件列表
            loadFiles();
        } else {
            showToast('生成缩略图失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('生成缩略图失败:', error);
        showToast('生成缩略图失败', 'error');
    }
}

// 转换为HLS
async function convertHLS(fileId) {
    try {
        const response = await fetch('/fs/api/files/convert-hls/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ id: fileId })
        });

        const result = await response.json();
        if (result.success) {
            showToast('HLS转换成功', 'success');
            // 重新加载文件列表
            loadFiles();
        } else {
            showToast('HLS转换失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('HLS转换失败:', error);
        showToast('HLS转换失败', 'error');
    }
}

// 删除文件
async function deleteFile(fileId) {
    if (!confirm('确定要删除这个文件吗？')) {
        return;
    }

    try {
        const response = await fetch('/fs/api/files/delete/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ id: fileId })
        });

        const result = await response.json();
        if (result.success) {
            showToast(result.message, 'success');
            // 重新加载文件列表
            loadFiles();
        } else {
            showToast('删除失败: ' + result.message, 'error');
        }
    } catch (error) {
        console.error('删除文件失败:', error);
        showToast('删除文件失败', 'error');
    }
}

// 格式化文件大小
function formatFileSize(bytes) {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// 显示提示消息
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);

    setTimeout(() => {
        toast.remove();
    }, 3000);
}
