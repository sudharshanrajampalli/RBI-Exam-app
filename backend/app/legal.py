"""Draft Terms and Privacy Policy pages. Fill in the [brackets] and review before launch.
This is a starting draft, not legal advice."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(include_in_schema=False)

STYLE = ("<meta name=viewport content='width=device-width,initial-scale=1'><style>body{font-family:system-ui;"
         "max-width:720px;margin:30px auto;padding:0 16px;line-height:1.6;background:#082424;color:#f4ecd8}"
         "h1,h2{color:#f2c94c}a{color:#f2c94c}</style>")

PRIVACY = """<h1>Privacy Policy — RBI Revise</h1><p>Last updated: [date]. Operator: [your name], [city], India.
Contact: [support email].</p>
<h2>What we collect</h2><ul>
<li>Account: username, optional email, and your password stored only as a one-way Argon2 hash. Nobody, including the admin, can read it.</li>
<li>Study data: notes you read, test answers and scores, revision schedule, exam date, points.</li>
<li>Files you upload (PDFs), used only to create your notes.</li>
<li>Push notification token, if you allow notifications.</li></ul>
<h2>How we use it</h2><p>To run the app: make notes and questions, schedule revision, show the leaderboard and send reminders.
We do not sell data or show ads.</p>
<h2>Who we share it with</h2><ul>
<li>Anthropic (Claude API) processes uploaded PDFs and written answers to create notes and marks.</li>
<li>[Hosting provider] stores the database. Expo/Google deliver push notifications.</li>
<li>Other members see your username, points, accuracy and counts on the leaderboard. The admin can hide you from it.</li></ul>
<h2>Admin access</h2><p>The app admin can see member usernames, emails, activity and progress, pause or delete accounts,
and issue a temporary password. The admin cannot see passwords.</p>
<h2>Retention and deletion</h2><p>Data is kept while your account exists. Delete your account any time in the app
(Me → Delete account) or at <a href='/account/delete'>/account/delete</a>. Deletion removes your account and study data
permanently within 30 days, including backups.</p>
<h2>Security</h2><p>HTTPS everywhere, hashed passwords, short-lived sessions, login rate limits.</p>
<h2>Children</h2><p>The app is for adult exam aspirants and is not directed at children under 18.</p>
<h2>Changes</h2><p>We will update this page and the date above if this policy changes.</p>"""

TERMS = """<h1>Terms of Use — RBI Revise</h1><p>Last updated: [date].</p><ul>
<li>RBI Revise is a study aid. It is not affiliated with the Reserve Bank of India, SEBI, NABARD, IRDAI or PFRDA.</li>
<li>Notes and questions are generated with AI and can contain mistakes. Check important facts with official sources.</li>
<li>Upload only material you have the right to use. Do not upload paid coaching material to share with others.</li>
<li>Don't misuse the service, attack it, or try to access other accounts. We may pause accounts that do.</li>
<li>The service is provided as is, without guarantees of exam results.</li>
<li>Contact: [support email].</li></ul>"""


@router.get("/legal/privacy", response_class=HTMLResponse)
def privacy():
    return STYLE + PRIVACY


@router.get("/legal/terms", response_class=HTMLResponse)
def terms():
    return STYLE + TERMS
