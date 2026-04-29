from django.core.management.base import BaseCommand
from fs.cache import FSCacheManager


class Command(BaseCommand):
    help = 'FS缓存管理：清理缓存、健康检查等'

    def add_arguments(self, parser):
        parser.add_argument(
            '--all-versions',
            action='store_true',
            help='清理所有版本的缓存（包括旧版本）',
        )
        parser.add_argument(
            '--health-check',
            action='store_true',
            help='执行缓存健康检查',
        )

    def handle(self, *args, **options):
        if options['health_check']:
            self.stdout.write('执行缓存健康检查...')
            issues = FSCacheManager.health_check()

            if not issues:
                self.stdout.write(
                    self.style.SUCCESS('缓存系统健康检查通过')
                )
            else:
                self.stdout.write(
                    self.style.ERROR('发现缓存问题:')
                )
                for issue in issues:
                    self.stdout.write(f'  - {issue}')

        elif options['all_versions']:
            self.stdout.write('清理所有版本的FS缓存...')
            FSCacheManager.invalidate_all_versions()
            self.stdout.write(
                self.style.SUCCESS('成功清理所有版本的FS缓存')
            )
        else:
            self.stdout.write('清理当前版本的FS缓存...')
            FSCacheManager.invalidate_fs_cache()
            self.stdout.write(
                self.style.SUCCESS('成功清理当前版本的FS缓存')
            )
