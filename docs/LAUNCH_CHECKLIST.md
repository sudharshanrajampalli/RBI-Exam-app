# Launch checklist: Google Play + website

## 1. Security (do before anyone else signs up)
- [ ] `ENVIRONMENT=production`. The server refuses to start without a strong `JWT_SECRET` and Postgres.
- [ ] Backend reached only over HTTPS. `CORS_ORIGINS` lists only your website.
- [ ] `ANTHROPIC_API_KEY` is set only on the server. It is never in the app or the website.
- [ ] A monthly spend limit is set in the Anthropic Console.
- [ ] Database backups are on (most Postgres hosts have a switch for this).
- [ ] Only one backend instance runs (the scheduled jobs and the login rate limiter live in memory).
- [ ] Your admin account has a strong, unique password.

Already built in: Argon2 password hashing, 30-minute access tokens with rotating refresh tokens, logout everywhere on password change or reset, lockout after 5 wrong passwords, rate limits, PDF type and size checks, answers checked on the server, admins can't read passwords, security headers.

## 2. Content and legal (important for a public app)
- [ ] **Copyright**: coaching PDFs (EduTap, Adda247 and others) are paid, copyrighted material. Don't share notes made from them with all users. Only share notes built from public sources such as RBI, PIB, SEBI and government press releases, or from your own writing. Members' own uploads stay private to them by design.
- [ ] Fill in the `[brackets]` in `backend/app/legal.py` (Privacy Policy and Terms), and have them reviewed.
- [ ] Say clearly in the store listing that the app is **not affiliated with RBI** or any regulator. Don't use the RBI logo or emblem.
- [ ] Set up a support email.

## 3. Google Play steps
- [ ] Create a Play Console developer account (one-time US$25).
- [ ] **New personal accounts must run a closed test with at least 12 testers, opted in continuously for 14 days**, before they can apply for production. Line up 15 to 20 friends early.
- [ ] Build: `eas build -p android --profile production`, then upload the `.aab` to the closed-testing track.
- [ ] **Data safety form**: declare username, email, study activity and files, plus the processors (Anthropic, your host, Expo push).
- [ ] **Account deletion**: give the in-app path (Me → Delete account) and the web link `https://<your-api>/account/delete`.
- [ ] Privacy policy URL: `https://<your-api>/legal/privacy`.
- [ ] Content rating questionnaire, target audience 18+, store listing, screenshots, and a 512×512 icon.
- [ ] After 14 days with 12+ testers, apply for production access.

## 4. Before each release
- [ ] `cd backend && pytest -q` passes.
- [ ] `cd app && npx tsc --noEmit` passes.
- [ ] Raise `android.versionCode` in `app/app.json`.

## Still to do before a large public launch
- Password reset by email (right now the admin resets passwords).
- Database migrations with Alembic instead of `create_all`.
- Redis-backed rate limiting and a separate worker for jobs, if you run more than one server.
- A paid plan or a stricter limit if AI costs grow with many users.
