# FS 模块静态文件说明

## 本地优先的JavaScript/CSS引用

为了提高性能和可靠性，FS模块实现了本地优先的资源加载策略：
- 优先加载本地静态文件
- 如果本地文件不存在或加载失败，自动fallback到CDN

## 当前使用的库和版本

### Masonry相关
- **Masonry CSS**: `masonry.min.css` (v4.2.2)
- **Masonry JS**: `masonry.pkgd.min.js` (v4.2.2)
- **ImagesLoaded**: `imagesloaded.pkgd.min.js` (v5)
- **Packery**: `packery.pkgd.min.js` (v2.1.2)

### HLS播放器
- **HLS.js**: `hls.min.js` (latest)

## 文件位置

```
fs/static/fs/
├── css/
│   ├── masonry.min.css          # Masonry布局样式
│   └── *.css                    # 其他样式文件
└── js/
    ├── masonry.pkgd.min.js      # Masonry布局JS
    ├── imagesloaded.pkgd.min.js # 图片加载检测
    ├── packery.pkgd.min.js      # Packery拖拽布局
    ├── hls.min.js              # HLS播放器
    └── *.js                    # 其他JS文件
```

## 下载完整文件

如果需要完整的本地文件，可以运行以下命令下载：

### Masonry相关文件
```bash
# 下载Masonry CSS
curl -o fs/static/fs/css/masonry.min.css https://unpkg.com/masonry-layout@4.2.2/dist/masonry.min.css

# 下载ImagesLoaded
curl -o fs/static/fs/js/imagesloaded.pkgd.min.js https://unpkg.com/imagesloaded@5/imagesloaded.pkgd.min.js

# 下载Masonry JS
curl -o fs/static/fs/js/masonry.pkgd.min.js https://unpkg.com/masonry-layout@4.2.2/dist/masonry.pkgd.min.js

# 下载Packery
curl -o fs/static/fs/js/packery.pkgd.min.js https://unpkg.com/packery@2.1.2/dist/packery.pkgd.min.js
```

### HLS.js
```bash
# 下载HLS.js
curl -o fs/static/fs/js/hls.min.js https://cdn.jsdelivr.net/npm/hls.js@latest/dist/hls.min.js
```

## 自动fallback机制

模板文件使用`onerror`事件来实现自动fallback：

```html
<!-- CSS fallback -->
<link rel="stylesheet" href="{% static 'fs/css/masonry.min.css' %}"
      onerror="this.href='https://unpkg.com/masonry-layout@4.2.2/dist/masonry.min.css'">

<!-- JavaScript fallback -->
<script src="{% static 'fs/js/masonry.pkgd.min.js' %}"
        onerror="this.src='https://unpkg.com/masonry-layout@4.2.2/dist/masonry.pkgd.min.js'">
</script>
```

这种方式确保了：
1. **性能优化**: 本地文件加载更快
2. **可靠性**: CDN作为备用方案
3. **渐进增强**: 即使本地文件缺失也能正常工作
