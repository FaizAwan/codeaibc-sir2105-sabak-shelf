# Deploy to the VPS (only with the owner's go-ahead)

1. **Check memory first:** `free -m` and `docker stats --no-stream`. Allow about 400 MB for SabakShelf (two web workers and PostgreSQL). Do not deploy if the server is already swapping heavily.
2. Point a subdomain at the server. Copy the project to `/opt/sabakshelf` without `.env`, `.venv` and `private_media`.
3. Create `/opt/sabakshelf/.env` from `.env.example`: new `SECRET_KEY` and `DB_PASSWORD` (`openssl rand -hex 32`), `DEBUG=0`, `TRUST_PROXY=1`, `ALLOWED_HOSTS=<subdomain>`, `CSRF_TRUSTED_ORIGINS=https://<subdomain>`, and the first super admin login. `chmod 600 .env`.
4. `docker compose --profile full up -d --build`. The web container migrates the database and creates the super admin.
5. nginx: HTTPS, proxy to `127.0.0.1:8020` (if nginx runs in Docker, join its network instead), and set:
   ```
   client_max_body_size 55m;
   proxy_read_timeout 150s;
   proxy_set_header Host $host;
   proxy_set_header X-Forwarded-Proto https;
   proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
   ```
   If Cloudflare or another proxy sits in front of nginx, also set up `real_ip` there. Otherwise every visitor seems to have one address and login limits hit everyone.
   Run `nginx -t` before reloading. Other clients' sites use the same nginx.
6. Log in, choose a new super admin password, then remove `SUPERADMIN_PASSWORD` from `.env`.

## Backup (daily, keep a copy off the server)
```
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > backup-$(date +%F).sql.gz
docker run --rm -v sabakshelf_uploads:/d -v "$PWD":/b alpine tar czf /b/uploads-$(date +%F).tgz -C /d .
```
Restore into an empty installation:
```
gunzip -c backup-DATE.sql.gz | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
docker run --rm -v sabakshelf_uploads:/d -v "$PWD":/b alpine tar xzf /b/uploads-DATE.tgz -C /d
```
Test a restore once before real schools depend on it.

Both are needed: the database holds the records, the volume holds the PDFs. Never run `docker compose down -v`; it deletes them.

## Super admin forgot the password
`docker compose exec web python manage.py changepassword <super admin email>`
