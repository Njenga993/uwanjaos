# Putting UwanjaOS online (Railway)

One Railway service runs the website and the API together, with a Postgres
database and a private storage bucket for uploaded files. You start on Railway's
free address (`something.up.railway.app`) and add your own domain later.

Never paste secrets (M-Pesa keys, bucket keys, the SECRET_KEY) into chat, issues
or the code. They go only into Railway's **Variables** tab.

## 1. Before you start

- Everything is pushed to GitHub (`Njenga993/uwanjaos`). The repo contains a
  `Dockerfile`, which Railway builds by itself.
- `git status` shows no `.env`, `db.sqlite3` or `media/` (they are ignored).
- `python manage.py test` passes on your machine.

## 2. The storage bucket (Cloudflare R2)

Club crests and player photos need somewhere that survives redeploys.

1. Cloudflare dashboard, **R2**, **Create bucket** (name it `uwanjaos-media`).
   Leave it **private**. Cloudflare may ask for a payment card; the free tier
   (10 GB) is plenty at first.
2. **R2 > Manage API tokens > Create API token**, permission *Object Read & Write*,
   limited to that bucket. Copy the **Access Key ID**, the **Secret Access Key**
   and your **S3 endpoint** (`https://<account-id>.r2.cloudflarestorage.com`).

The site gives out short-lived signed links, so photos are never public.

## 3. Email

Sign-up needs a verification email, so real email must work before anyone can
register. Easiest free options:

- **Brevo** (300 emails/day): create an account, verify your sender address, then
  *SMTP & API > SMTP* gives the host `smtp-relay.brevo.com`, port `587`, a login
  and an SMTP key.
- **Gmail** for a small pilot: turn on 2-step verification, create an *App
  password*, host `smtp.gmail.com`, port `587`.

## 4. Create the project on Railway

1. railway.com, **New Project > Deploy from GitHub repo**, choose `uwanjaos`.
   Railway finds the `Dockerfile` and starts a build.
2. In the same project: **+ New > Database > PostgreSQL**.
3. Open the web service, **Settings > Networking > Generate Domain**.
4. Open **Variables** and add (names exactly as written):

| Variable | Value |
|---|---|
| `DEBUG` | `False` |
| `SECRET_KEY` | a long random string (`python -c "import secrets; print(secrets.token_urlsafe(60))"`) |
| `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (Railway's reference to the database) |
| `NUM_PROXIES` | `1` |
| `AWS_STORAGE_BUCKET_NAME` | `uwanjaos-media` |
| `AWS_ACCESS_KEY_ID` | from step 2 |
| `AWS_SECRET_ACCESS_KEY` | from step 2 |
| `AWS_S3_ENDPOINT_URL` | the R2 endpoint from step 2 |
| `EMAIL_HOST` | e.g. `smtp-relay.brevo.com` |
| `EMAIL_PORT` | `587` |
| `EMAIL_USER` | your SMTP login |
| `EMAIL_PASSWORD` | your SMTP key |
| `DEFAULT_FROM_EMAIL` | `UwanjaOS <you@yourdomain>` (an address you verified) |
| `CONTACT_EMAIL` | where contact-form messages should also arrive (optional) |
| `ADMIN_EMAIL` | your email, for the first administrator |
| `ADMIN_PASSWORD` | a strong password, used once (see step 5) |

`RAILWAY_PUBLIC_DOMAIN` is added by Railway itself. The site uses it for the
allowed host and for the links inside emails, so no address needs typing.

5. Railway redeploys. The first start creates all database tables and your
   administrator account. **Then delete `ADMIN_EMAIL` and `ADMIN_PASSWORD`** from
   Variables (if left, the password is reset on every deploy).

## 5. First login and set-up

1. Open `https://<your-address>/admin/` and sign in with that email and password.
2. Create the organisation(s) (for example FKF Nakuru) and give users their roles,
   exactly as you do on your own machine.
3. Add a News post and check the contact page.
4. Register a test club, upload a crest, and check the crest shows (that proves the
   bucket works). Sign up with a second email and check the verification email
   arrives (that proves email works).

## 6. M-Pesa

- While testing, keep `MPESA_MODE=sandbox` or set entry fees to 0.
- **Do not use `MPESA_MODE=simulate` with real fees.** Any club admin could mark
  an entry as paid without paying.
- Live payments need a Daraja production app (paybill or till). Then set
  `MPESA_MODE=production`, `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`,
  `MPESA_SHORTCODE`, `MPESA_PASSKEY`, `MPESA_CALLBACK_BASE_URL`
  (`https://<your-address>`) and `MPESA_CALLBACK_TOKEN` (a new long random
  string). Run one real payment of KES 10 before opening entries.

## 7. Your own domain (later)

1. Buy the domain (a `.co.ke` through a KENIC registrar, or a `.com`).
2. Railway > web service > **Settings > Networking > Custom Domain**; add the DNS
   record Railway shows at your registrar.
3. Add Variables: `ALLOWED_HOSTS` (`yourdomain.co.ke,www.yourdomain.co.ke`) and
   `FRONTEND_URL` (`https://yourdomain.co.ke`). Update `MPESA_CALLBACK_BASE_URL`.

## 8. Before real players' details go in

- **Backups:** switch on database backups if your Railway plan offers them, and
  take a manual copy (`pg_dump`) before any big change.
- **Kenya Data Protection Act:** you hold names, ID numbers and photos of players
  (some may be minors). Register with the Office of the Data Protection
  Commissioner as a data controller, and publish a short privacy notice.
- **Watch it:** Railway > Deployments > View logs shows errors. Check them after
  each release.

## Updating the site

Push to `main`. Railway rebuilds and redeploys, and runs `migrate` automatically.
Developing locally works as before (`DEBUG=True`, SQLite, the `media/` folder).
