# SabakShelf

Read `INTENT.md`, then `SPEC.md` and the spec it lists. Django 5.2 + PostgreSQL 16. Run and test commands are in `README.md`, deployment in `DEPLOY.md`.

## Rules
- What a user may see is decided only in `library/access.py`. Never filter by a school taken from the URL or a form; use `request.user.school`. Another school's object is a 404.
- Plan limits, expiry and payments live only in `billing/services.py`. `billing/middleware.py` blocks expired schools.
- Uploads have no public URL. Serve them with `library/views_files.stream` after a permission check.
- A `licensed` PDF must have an owner school (form + database constraint). Do not weaken this.
- PINs are shown once and stored only hashed. Never log or store them readable.
- Students' usernames are stored as `<school code>/<local_username>`, so a school code cannot simply be edited.
- `SECURE_REFERRER_POLICY` must keep sending a referrer, or YouTube embeds fail.
- `stream()` sends only JPG, PNG and WebP as pictures; anything else is a download. Never guess a type from a file name.
- A form that adds something gets `{% form_token %}`, and its view calls `accounts.once.first_time` inside the saving transaction.
- Check numbers from a request with `accounts.numbers.is_id`, not `isdigit()`.
- Login limits are explained in `accounts/auth.py`. Call `clear_failures` after setting a PIN or password.
- Tests first, always on PostgreSQL (`db-test`, port 5433).
- Plain English for the interface, no emojis. Do not claim on the website what the app cannot do.
- No passwords or keys in markdown files. Record each change in the spec and `SPEC.md`.