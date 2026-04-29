/**
 * 壁纸画廊JavaScript功能文件
 */

(function() {
    'use strict';
    
    /**
     * 计算当前Wallhaven应用的基础路径，例如 /w
     * @param {string} fallback 默认路径
     * @returns {string}
     */
    function getAppBasePath(fallback) {
        const segments = window.location.pathname.split('/').filter(Boolean);
        if (segments.length > 0) {
            return `/${segments[0]}`;
        }
        return fallback;
    }

    const downloadBasePath = window.__WALLHAVEN_BASE_PATH__ || getAppBasePath('/w');
    
    const modal = document.getElementById('wallpaperModal');
    const modalImage = document.getElementById('modalWallpaper');
    const modalClose = document.getElementById('modalClose');
    const downloadButtons = document.querySelectorAll('.btn-download');
    
    // 打开模态框
    document.querySelectorAll('.wallpaper-wrapper').forEach(wrapper => {
        wrapper.addEventListener('click', function() {
            const wallpaperUrl = this.getAttribute('data-wallpaper-url');
            if (wallpaperUrl && modal && modalImage) {
                modalImage.src = wallpaperUrl;
                modal.style.display = 'block';
            }
        });
    });
    
    // 关闭模态框
    if (modalClose) {
        modalClose.addEventListener('click', function() {
            if (modal) {
                modal.style.display = 'none';
            }
        });
    }
    
    if (modal) {
        modal.addEventListener('click', function(e) {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    }
    
    // 下载功能
    downloadButtons.forEach(button => {
        button.addEventListener('click', function(e) {
            e.stopPropagation();
            const wallpaperId = this.getAttribute('data-wallpaper-id');
            const statusDiv = document.getElementById(`status-${wallpaperId}`);
            
            if (!wallpaperId) return;
            
            this.disabled = true;
            this.textContent = '下载中...';
            if (statusDiv) {
                statusDiv.textContent = '正在下载...';
            }
            
            const csrfToken = getCSRFToken();
            if (!csrfToken) {
                this.disabled = false;
                this.textContent = 'Download';
                if (statusDiv) {
                    statusDiv.textContent = '无法获取CSRF token';
                    statusDiv.style.color = '#dc3545';
                }
                return;
            }
            
            const startDownloadUrl = `${downloadBasePath}/download/${wallpaperId}/`;
            const statusUrl = `${downloadBasePath}/download/status/${wallpaperId}/`;

            // 发送异步下载请求（后端会在后台继续下载）
            fetch(startDownloadUrl, {
                method: 'POST',
                headers: {
                    'X-CSRFToken': csrfToken,
                    'Content-Type': 'application/json'
            }
            })
            .then(response => response.json())
            .then(data => {
                if (!data.success) {
                    this.disabled = false;
                    this.textContent = 'Download';
                    if (statusDiv) {
                        statusDiv.textContent = '下载失败：' + (data.message || '未知错误');
                        statusDiv.style.color = '#dc3545';
                    }
                    return;
                }

                // 后端如果已经是已下载则直接展示
                const initialStatus = (data.status || '').toString().toLowerCase();
                if (initialStatus.includes('已下载') || initialStatus.includes('success')) {
                    this.textContent = '已下载';
                    this.disabled = true;
                    this.classList.add('downloaded');
                    if (statusDiv) {
                        statusDiv.textContent = '下载完成！';
                        statusDiv.style.color = '#28a745';
                    }
                    return;
                }

                // 轮询下载状态，避免等待导致的请求被中断问题
                let attempts = 0;
                const maxAttempts = 240; // 最多轮询约 8 分钟
                const pollMs = 2000;

                const pollOnce = () => {
                    attempts += 1;
                    fetch(statusUrl, { method: 'GET' })
                        .then(resp => resp.json())
                        .then(stData => {
                            const st = (stData.download_status || '').toString().toLowerCase();

                            if (st.includes('已下载') || st.includes('success')) {
                                this.textContent = '已下载';
                                this.disabled = true;
                                this.classList.add('downloaded');
                                if (statusDiv) {
                                    statusDiv.textContent = '下载完成！';
                                    statusDiv.style.color = '#28a745';
                                }
                                return;
                            }

                            if (st.includes('失败') || st.includes('error') || st.includes('failed')) {
                                this.disabled = false;
                                this.textContent = 'Download';
                                if (statusDiv) {
                                    statusDiv.textContent = '下载失败';
                                    statusDiv.style.color = '#dc3545';
                                }
                                return;
                            }

                            if (attempts >= maxAttempts) {
                                if (statusDiv) {
                                    statusDiv.textContent = '下载状态检查超时';
                                    statusDiv.style.color = '#6c757d';
                                }
                                return;
                            }

                            setTimeout(pollOnce, pollMs);
                        })
                        .catch(() => {
                            if (attempts >= maxAttempts) return;
                            setTimeout(pollOnce, pollMs);
                        });
                };

                setTimeout(pollOnce, 200);
            })
            .catch(error => {
                this.disabled = false;
                this.textContent = 'Download';
                if (statusDiv) {
                    statusDiv.textContent = '下载失败：' + error.message;
                    statusDiv.style.color = '#dc3545';
                }
            });
        });
    });
})();
