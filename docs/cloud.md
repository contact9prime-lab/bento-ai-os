# Put Bento in the cloud

Your own Bento at an https address, running while your computer is off, for free.

## Railway: sign in, and Bento sets it up

From a Bento you already run. There is no form to fill in, no storage bucket and no card.

1. Open Settings → System → **Put Bento in the cloud** and press **Continue with Railway**.
2. Railway's own page asks you to sign in (make a free account if you have none) and to tick the
   workspace Bento may use. Your browser comes back to Bento, signed in.
3. Bento suggests a password for the new machine. Change it if you like, and write it down: Bento
   doesn't keep it.
4. Press **Set it up on Railway**. Bento makes a project called Bento there, adds a disk for its
   memory, gives it an address and builds it. The first build takes about five minutes, and you
   can leave the page.
5. When it's up, the card shows its address. It is already paired as this machine's
   [standby](standby.md): it holds a sealed copy and takes over only while your computer is away.
   Untick "Pair it as this machine's standby" before step 4 to use it on its own.

![Settings → System → Put Bento in the cloud, before signing in: Continue with Railway](screenshots/cloud-railway-sign-in.png)

![Signed in: what will be made, the new machine's password, and the standby tick](screenshots/cloud-railway-ready.png)

![While it works, the card says which step it is on](screenshots/cloud-railway-working.png)

![Up: its address, paired as this machine's standby, with Open it, Open on Railway and Remove](screenshots/cloud-railway-up.png)

On a phone the same card is one column:

![The same card on a phone, ready to set up](screenshots/cloud-railway-ready-phone.png)
![On a phone, once it's up: its address, paired as the standby, and the three buttons](screenshots/cloud-railway-up-phone.png)

In a terminal, with Bento running or not:

```bash
bento cloud railway deploy     # signs in if needed, shows what it will make, asks for a password
bento cloud railway            # where it is and how it is
bento cloud railway retry      # after a stop: carries on with what was already made
bento cloud railway remove     # deletes the machine and its disk, after you type "remove"
bento cloud railway logout     # asks whether to delete it first
```

![bento cloud railway and bento standby in a terminal](screenshots/cloud-railway-terminal.png)

Signing in from another device, or over SSH? Railway sends your browser back only to an https
address, or to `http://127.0.0.1` on the machine itself. So:

- **Reached over https** (Tailscale's `https://<name>.ts.net`, or your own certificate): Railway
  brings you back to that same address, and Bento opens on the card with "Signed in to Railway.
  Next, set it up."
- **Reached over plain http from another device**: Railway sends you to `http://127.0.0.1…`, which
  won't load there. The card shows a box for it: copy the whole address from the browser's bar and
  paste it in. The terminal asks for it the same way.
- **Reached over Tailscale on plain http** (`http://100.x.y.z:8321`, or a `.ts.net` name without
  https): the card offers **Use the https address** first. It opens Bento at the machine's
  https name on your tailnet, turning it on with `tailscale serve` if it isn't on yet, and you
  sign in there once; from then on Railway brings you straight back. Only your own devices on
  the tailnet reach that name. Two one-time things Tailscale may ask for, and the card says
  which: HTTPS certificates switched on for the tailnet (login.tailscale.com/admin/dns), and,
  when Bento doesn't run as root, `sudo tailscale set --operator=$USER`. MCP sign-ins offer the
  same.

![The Railway card reached over Tailscale on plain http](screenshots/railway-tailnet-desk.png)
![The same card on a phone over Tailscale, with Use the https address above Continue](screenshots/railway-tailnet-phone.png)

At the machine itself, the page Railway brings you back to says what to do next and has a
**Back to Bento** button that opens the card.

### When it doesn't come up

- **"Railway builds from GitHub only when your Railway account is linked to GitHub…"** Railway
  won't build from a GitHub repository, even a public one, until your Railway account is linked to
  a GitHub account. Link it in Railway's account settings and press **Try again**. Try again uses
  the project, disk and address already made, so it doesn't make a second project (the Free plan
  allows one). Once Bento's image is published, Bento starts from that and needs no GitHub link.
- **Remove says Railway didn't let it delete the project.** A sign-in made before 0.100.74 can make
  projects but can't delete them. Delete it on Railway (Open on Railway, the project's Settings,
  Delete project) and press Remove again, which notices it's gone. Or sign out and sign in again:
  Bento now asks for a sign-in that can remove what it makes.

![Stopped: the reason in words, with Try again, Remove what it made… and Open on Railway](screenshots/cloud-railway-try-again.png)

### Signing out

Signing out while a cloud Bento is running asks first: **Sign out only** leaves it running (sign in
again to remove it from here), and **Delete it and sign out** removes it from Railway, after you
type "remove", then signs out. `bento cloud railway logout` asks the same.

![Sign out of Railway? Cancel, Delete it and sign out, or Sign out only](screenshots/cloud-railway-sign-out.png)

### What it costs, and what it is

- **Free.** Railway's Free plan is $5 of usage a month with no card. Bento should use about $1.50
  of it: that is worked out from Bento's measured memory (about 120 MB) and Railway's prices, and
  not yet read off a real bill.
- **A new Railway account starts on a 30-day trial.** When it ends, choose the Free plan on
  Railway's Plans page and redeploy, or your service stays stopped.
- **Half a gigabyte of memory and of disk.** That suits a standby, reaching Bento from your phone,
  Telegram and schedules. A workspace bigger than the disk won't fit in a copy.
- **It sleeps when nothing is sent for a few minutes** and wakes on the next visit. A paired
  standby hears from your computer every 30 seconds, so it stays awake.
- **No agent app is signed in there.** Claude Code, Antigravity CLI and Codex are signed in on your
  computer, so the cloud Bento needs a model key of its own to answer by itself.
  [Models →](models.md)

### A template, and a Deploy on Railway button

A Railway template is the whole machine saved as one thing: the image, its password, its disk,
its address and its health check. Once Bento's is published, two things get quicker:

- **Somebody with no Bento yet** presses the Deploy on Railway button, types a password on
  Railway's page, and gets a running Bento. It can't pair itself as a standby, because no Bento
  set it up; pair it afterwards with a code from its own screen.
- **Your Bento deploys it in one call**, instead of making the service, the disk, the settings
  and the address one after another. It reads the template first and deploys it only when it is
  Bento's: one service, Bento's published image, the password and pairing variables and nothing
  else, a disk at `/data`, an address. Anything else, or Railway refusing it, and Bento makes the
  parts itself as before, and the card says why.

It is published once, from a Railway account, in Railway's template composer. `bento cloud
railway template` prints the six steps with the exact values, and the button once there is a
code. Leave the password variable empty: a template is public, and every deploy asks for its own.

The template doesn't make Bento start faster; the image does. Each start on Railway is a fresh
copy of the image, so Bento is compiled when the image is built rather than on every start, and
the container starts Python directly instead of through `uv run`. A check on every change to the
image times a fresh start of the published image beside the new one.

### How it works

- **Your Bento signs in, and nobody else's server is involved.** Bento registers its own sign-in
  client with Railway for this machine's address, so there is no shared secret and nothing for you
  to register. The sign-in's tokens stay in this machine's vault.
- **What you see is what is made.** The steps on the card are read from the same plan the deploy
  follows. The password goes to Railway as the new machine's setting and is not kept here.
- **It pairs itself.** Your Bento makes a long one-time code, hands it to the new machine as a
  setting, pairs as soon as the machine answers, and takes the setting away again.
- **A deploy that stops keeps what it made.** The card says where it stopped and offers Try again
  and Remove. Nothing in your Railway account is deleted unless you ask.
- **It asks to manage the workspace you tick**, because a narrower sign-in can make projects and
  not delete them, and Remove would then fail.
- **Only an admin can do this**, and each step is a row in the ledger (`cloud.signin`,
  `cloud.deploy`, `cloud.deployed`, `cloud.remove`). No agent tool reaches it.

### Tested

The whole flow runs against a stand-in Railway written from Railway's docs and published schema:
a real Bento signs in, deploys, and a second real Bento started with the settings it was handed
pairs as the standby and receives its first copy (`packaging/dev/railway/run.py`, 20 seconds).
Checked against Railway itself without an account: registering the sign-in client works, its
sign-in page accepts that client, and its API has every call the deploy makes. Railway refuses a
plain-http sign-in address on anything but 127.0.0.1 and accepts an https one, which is why only
https brings you back.

**First run on a real account (0.100.73)** found three things, now fixed and replayed against the
stand-in made to answer as that account did (`packaging/dev/railway/real_account.py`): the build
refused because the account had no GitHub link, Remove was "Not Authorized" for a sign-in with a
member's rights, and the browser was sent to 127.0.0.1 on another device. Then the published
image had never been built (0.100.75) and Railway's health check was refused by name (0.100.76).
A whole deploy came up on a real account on 2026-12-12. Not yet seen: the bill, and the template
road, which waits for the template to be published.

## Render: a button, and a storage bucket

For a cloud Bento with no Bento of your own to start from. It takes about five minutes and no
terminal, and you fill in five boxes on Render's page:

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/contact9prime-lab/bento-ai-os)

1. **Make a free storage bucket for its memory.** [Sign up for Backblaze B2](https://www.backblaze.com/sign-up/cloud-storage)
   (10 GB free for good, no card, and you can sign up with Google). Then:
   - **Buckets → Create a Bucket**: give it a unique name and keep it **Private**.
   - **Application Keys → Add a New Application Key**: allow access to that bucket only, with
     **Read and Write**. Copy the **keyID** and the **applicationKey**; the second is shown once.
   - Note the bucket's **Endpoint** from its card under Buckets (`s3.us-west-004.backblazeb2.com` or similar).
2. **Press the button** and sign in to Render with GitHub, GitLab or Google. No card.
3. Render shows five boxes. Type a password in **AGENTOS_PASSPHRASE**; it's the lock on your cloud
   Bento and it seals the memory, so make it long (Settings → System → Put Bento in the cloud
   suggests one). Fill in the bucket: **BENTO_STORAGE_ENDPOINT** (the Endpoint),
   **BENTO_STORAGE_BUCKET** (its name), **BENTO_STORAGE_KEY_ID** (the keyID) and
   **BENTO_STORAGE_SECRET** (the applicationKey).
4. Press **Deploy Blueprint**. The first build takes about five minutes.
5. Open the address Render gives you (`https://bento-….onrender.com`) and sign in with that
   password. Setup starts as it does on a new computer.

The same choices are in Settings → System → **Put Bento in the cloud**, and in a terminal:

```bash
bento cloud
```

![Under Other ways: a free storage bucket, a suggested password and Deploy on Render](screenshots/cloud-deploy.png)

## How it stays working on a free plan

Render's free plan has no card and no bill, and two catches. Bento handles both:

- **The disk is wiped on every restart** (Render restarts free services when it likes, and on
  every deploy). So Bento keeps its home in **your own storage bucket**, sealed with your password
  before it leaves the machine: it saves within a couple of minutes of a change, and once more when
  Render stops it. On the next start it finds an empty disk, brings the home back from the bucket,
  and carries on. The storage service only ever holds a sealed file; without your password it is
  noise.
- **It sleeps after 15 minutes with no visitors.** Missions, schedules and Telegram need it awake,
  so the free blueprint has it visit its own address every ten minutes. One service uses about 744
  of Render's 750 free hours a month. If you run other free services on Render, set
  `BENTO_KEEP_AWAKE` to `0` and it will sleep when idle and wake (in about a minute) when you open it.

Settings → System → Put Bento in the cloud shows, on the cloud machine itself, where its memory is
kept and when it was last saved, with **Save now**. `bento keep` says the same in a terminal.

![The free cloud Bento's Settings: memory kept in its storage bucket, saved a moment ago](screenshots/free-cloud-kept.png)

### Other storage

Any S3-compatible storage works; Bento talks to it directly and needs nothing installed. Fill in the
same four boxes from whichever you choose:

| Storage | Free | Endpoint |
|---|---|---|
| [Backblaze B2](https://www.backblaze.com/sign-up/cloud-storage) | 10 GB, for good. No card. | `s3.<region>.backblazeb2.com`, on the bucket's card |
| [Cloudflare R2](https://dash.cloudflare.com/sign-up) | 10 GB a month. Asks for a card to switch R2 on. | `<account id>.r2.cloudflarestorage.com`, under the bucket's Settings |
| [Tigris](https://console.storage.dev) | 5 GB a month. No card to start. | `t3.storage.dev` |
| Amazon S3, Wasabi, iDrive e2, MinIO, your own | depends | the service's S3 endpoint; set `BENTO_STORAGE_REGION` if the endpoint does not name the region |

Give the key access to that one bucket, read and write, and nothing else. Each save writes the
copy that is not current and then a small index naming it, so the copy before always stays whole.
A sealed home with a large workspace is kept without the workspace once it passes 200 MB.

## What you get

- **HTTPS**, from Render. Your password and your session never cross the internet in the clear.
- **A lock from the first second.** The password is asked for on Render's page and never written
  in any file, so there is no moment when the machine is open.
- **Your memory across restarts**, kept in your own bucket as above.
- **A small machine**: 512 MB and a tenth of a processor. Bento idles at about 100 MB; a chat turn
  waits on the model, not on the machine.
- **No local model.** A cloud server has no graphics card, so add a key in Settings → AI providers
  when setup asks for a brain. Google's Gemini API has a free tier (a key from Google AI Studio,
  signed in with Google), and OpenRouter lists free models.

### Tested the way Render runs it

The image was run here with Render Free's limits: 0.1 CPU, 512 MB, Render's `PORT`, and no volume
at all, so every start is an empty disk. The storage and the model were stand-ins
(`packaging/dev/free-cloud/`): the storage checks every request's signature the way Backblaze or
Cloudflare does, and the model calls Bento's real `remember` tool and answers only from what Bento
puts in its prompt. Render and a real storage service could not be reached from the test machine.
The request signing was also checked against AWS's own library and its published example, and the
save and restore against moto, a fuller S3 implementation.

| Step | Result |
|---|---|
| First start on an empty disk | Answered after 64 s (slow processor); nothing kept yet, so it starts fresh |
| "Remember that my favourite colour is teal" | Called the `remember` tool, then "From what I remember: my favourite colour is teal" on the next question |
| First save to the bucket | 18 KB sealed, plus a small index, within seconds of the change |
| Render stops it (SIGTERM) | Stopped in 3.8 s; the last save went to the second slot and carried something said 4 s before the stop |
| A new container on an empty disk | Answered after 54 s; restored 392 KB from the bucket in 2.1 s; the sign-in from before still worked |
| "What do you remember about me?" | "From what I remember: the launch is on the 14th; my favourite colour is teal", and all four chats were there |
| Memory in use | About 100 to 160 MB of the 512 MB |

<img src="screenshots/free-cloud-signin.png" alt="The free cloud Bento's sign-in page on a phone" width="260"> <img src="screenshots/free-cloud-after-restart-phone.png" alt="On a new container with an empty disk, it still remembers" width="260">

Before the restart, on the first container:

![Chat on the first container: it remembers within the same machine](screenshots/free-cloud-first-chat.png)

After it, on a new container whose disk started empty:

![Chat on the new container: it still knows](screenshots/free-cloud-after-restart.png)

### Paying instead

For a machine that never sleeps and keeps its own disk: deploy the same way, then in Render open
the service, then its Settings, **Instance Type**, Starter, and **Disks** → add 1 GB at `/data`. It costs
about $7 a month plus about $0.25 a month for the disk (Render's prices as of October 2026). You can
then remove the four `BENTO_STORAGE_` settings, `BENTO_EPHEMERAL` and `BENTO_KEEP_AWAKE`.

## Once it's up

Two things this OS already does with a cloud machine:

- **Use it as your standby.** On the cloud Bento, open Settings → System → Cloud standby and press
  **Show a code**. On your computer, type the cloud's address and that code and press **Pair**. Your
  computer does the work; the cloud takes over only while your computer is away.
  [Cloud standby →](standby.md)
- **Move this machine there.** Settings → System → Backup on your computer, then **Restore from a
  backup** on the cloud Bento. Everything comes across: accounts, memory, missions, the vault.
  [Backup →](backup.md)

Want people to have their own sign-in instead of one shared password? Add accounts in the Users
app. Accounts replace the password once there is one. [Users →](users.md)

**The Web window in the cloud.** The image comes with
[Bento's own browser](live-windows.md#bentos-own-browser), so the Web window, recordings and
pictures of pages work there. Give a machine that uses them 1 GB of memory. To build an image
without it: `--build-arg BROWSER=0`.

## Other ways

**Fly.io**, four commands in a terminal, also with HTTPS and a disk. About $3 a month for a 512 MB
machine plus $0.15 a month per GB of disk.

```bash
git clone https://github.com/contact9prime-lab/bento-ai-os.git && cd bento-ai-os
fly launch --copy-config --no-deploy
fly secrets set AGENTOS_PASSPHRASE='<your password>'
fly deploy --volume-initial-size 1
```

`fly.toml` keeps the machine awake (`auto_stop_machines = "off"`): missions, schedules and
Telegram need it running, and a machine woken by the next web request would have missed them.

**Your own server**, any Linux machine you can reach (Hetzner, DigitalOcean, Lightsail):

```bash
curl -fsSL https://raw.githubusercontent.com/contact9prime-lab/bento-ai-os/master/install.sh | sh -s -- --yes --passphrase='<your password>'
```

This one has no HTTPS of its own. Put Caddy, a Cloudflare Tunnel or Tailscale in front of it before
you use it over the internet. [Remote access →](remote-access.md)

**Any Docker host** runs the image as it is: publish port 8321 (or set `PORT`), mount a volume at
`/data` and set `AGENTOS_PASSPHRASE`.

## Not offered, and why

| Host | Why not |
|---|---|
| Koyeb | Its free machine sleeps after an hour without visitors, and it now asks for a card. |
| Hugging Face Spaces | Free machines sleep after two days, and a Docker app there now needs a paid plan. |
| Northflank | Its free plan asks for a payment method. |
| Cloudflare Containers | Not on the free plan, and the disk is wiped when it sleeps. |
| Oracle Always Free | Asks for a card, and takes back machines that look idle. |
| DigitalOcean App Platform | No free plan for a server, and no disk. |
| Google Cloud Run | No disk, so every restart forgets everything. |

Free virtual machines with a real disk exist (Google Cloud's e2-micro, Oracle's Always Free). They
cost nothing but ask for a card to sign up and are not one click; the "your own server" line above
works on them.

## When something goes wrong

**"This machine doesn't answer to the name …".** Render's and Fly's own names work by themselves. For your
own domain, or any other host, set `AGENTOS_ALLOWED_HOSTS=bento.example.com` in the host's environment.

- **The deploy says it failed its health check.** The first build is slow, and the free machine
  takes about a minute to start. Render checks `/login`, which answers once the server is up; give
  it the full five minutes before retrying. On Railway, Bento's image before 0.100.76 always failed it:
  Railway checks as `healthcheck.railway.app` and Bento refused that name. Press Try again once the
  newer image is published.
- **"Memory not saved: Backblaze B2 refused the key."** The key was deleted, or the keyID and the
  secret were swapped. Make a new application key for the bucket, then in Render open the service →
  Environment, replace `BENTO_STORAGE_KEY_ID` and `BENTO_STORAGE_SECRET` and save.
- **"…has no bucket named …"** or **"…wants another region"**. Check `BENTO_STORAGE_BUCKET` and
  `BENTO_STORAGE_ENDPOINT` against the bucket's page. A service whose endpoint does not name its
  region needs `BENTO_STORAGE_REGION` too.
- **It started fresh and says the kept copy is sealed with another password.** You changed
  `AGENTOS_PASSPHRASE`. The old copy in the bucket is left exactly as it is; put the old password
  back and restart to use it. Until then this machine saves next to it, under a new name.
- **It says it forgets everything when it restarts.** There is no bucket. Add the four
  `BENTO_STORAGE_` settings in Render's Environment.
- **Forgot the password.** In Render, open the service → Environment, change `AGENTOS_PASSPHRASE`
  and save. On the free plan that means the kept copy can no longer be opened (see above); on a plan
  with a disk, Bento restarts with the new password and every device signs in again. Restarting with
  the same password keeps everyone signed in.
- **Render says the repository has no render.yaml.** The button reads `render.yaml` from the
  repository's default branch. A fork deploys itself: Settings and `bento cloud` point the button
  at the repository this machine updates from.

## How it works

`render.yaml` (the button's blueprint) describes the free service: the Dockerfile in this
repository, the password and the bucket from Render's secret store, `BENTO_EPHEMERAL` and
`BENTO_KEEP_AWAKE`, and `/login` as the health check, because it answers without a session.
`fly.toml` is the same with a disk at `/data` instead of the bucket. The container's entrypoint
brings the memory back from the bucket (`bento keep restore`, only into an empty home), listens on the
`PORT` the host hands it (Render uses 10000), turns remote access on with the password, and starts
the server, which saves to the bucket when something changes and once more when it is stopped
(`agentos/keep.py`). `agentos/clouddeploy.py` is the one list of options that Settings,
`bento cloud` and this page describe. `tests/test_cloud_deploy.py` and `tests/test_keep.py` check
the blueprint and the copy; `packaging/dev/free-cloud/run.py` is the run in the table above.

Also tested with a disk the way Render's paid plan runs it (`PORT=10000`, a volume at `/data`, a
proxy's `X-Forwarded-Proto: https`): `/login` answers 200 and the API 401 without a session, a
signed-in save works through the cross-origin guard, and a restart keeps both the data and the
session.
