1. Chạy ở thư mục gốc repo.

   ```Shell
   VERSION=1.0.0

   # Image production: không truyền INSTALL_DEV, chạy gunicorn thay vì runserver
   docker build -f deploy/Dockerfile -t vulntrack:$VERSION .
   # VPS ARM thì dùng: docker buildx build --platform linux/arm64 -f deploy/Dockerfile -t vulntrack:$VERSION --load .

   # Kiểm tra trong image không có .env hay tệp lạ
   docker run --rm --entrypoint sh vulntrack:$VERSION -c 'ls -a /app /app/backend'

   # Xuất ra file nén kèm mã kiểm tra
   docker save vulntrack:$VERSION | gzip > vulntrack-$VERSION.tar.gz
   sha256sum vulntrack-$VERSION.tar.gz > vulntrack-$VERSION.tar.gz.sha256
   ```
2. Những file gửi cho Devops

`vulntrack-1.0.0.tar.gz` và `.sha256`

`docker-compose.yml` (bản production)

`.env`

`nginx.conf.example`

`backup.sh`

Hướng dẫn

3. Việc DevOps làm trên VPS
4. Start

Tạo superuser docker compose exec web python manage.py createsuperuser
