# RedLine DevOps Setup: What YOU Need To Do

**Time needed from you: about 30–40 minutes.** After you've done everything below, send Claude the "hand-off message" at the end and Claude will build the rest: the branches, the CI pipeline, the ML gate, the deploy and the demo guide.

---

## 0. Why Azure and not Vercel or Render

| Option | Can it run RedLine? | Why |
|---|---|---|
| **Vercel** | ❌ No | It only hosts static frontends and serverless functions. RedLine needs long-running containers: Postgres, Redis, Redpanda (Kafka), ClickHouse, 3 API services, 2 background workers and nginx. None of these can run on Vercel. |
| **Render (free)** | ❌ No | Free web services get 512 MB RAM and go to sleep after 15 minutes. Background workers aren't free. You can't run Redpanda or ClickHouse there, and the free Postgres is deleted after 30 days. The demo would break or take 1 minute to wake up in front of the panel. |
| **Azure for Students** | ✅ Yes | A real Linux VM where everything runs with Docker Compose. You get **$100 free credit with no credit card**. The VM we'll use costs about $1/day, so the credit lasts around 3 months. Azure also gives you a **free domain name**: `<name>.<region>.cloudapp.azure.com`. |

So: **Azure for Students, one VM, and the free Azure domain.**

---

## 1. Activate Azure for Students (5 min)

1. Go to **https://azure.microsoft.com/en-in/free/students**
2. Click **Start free**.
3. Sign in with a Microsoft account. Personal is fine.
4. Verify with your **college email address**. You'll get a verification email; click the link.
5. Fill in the form. **No credit card is asked for.**
6. When it's done you land on **https://portal.azure.com**. In the top search bar type **"Subscriptions"**. You should see **"Azure for Students"** with Status **Active**.

> If your college email isn't accepted, the fallback is the **GitHub Student Developer Pack**: education.github.com/pack → DigitalOcean $200 credit. Tell Claude if you go this way; the steps are almost the same.

---

## 2. Create the virtual machine (10 min)

In the portal search bar, type **"Virtual machines"** → **+ Create** → **Azure virtual machine**.

### Tab "Basics"

| Field | Value |
|---|---|
| Subscription | **Azure for Students** |
| Resource group | **Create new** → `redline-rg` |
| Virtual machine name | `redline-vm` |
| Region | **(Asia Pacific) Central India**. If that's greyed out or not allowed, pick **South India** or **East US**. Student subscriptions only allow some regions; any allowed one works. |
| Availability options | **No infrastructure redundancy required** |
| Security type | **Standard** |
| Image | **Ubuntu Server 24.04 LTS - x64 Gen2**. 22.04 LTS is also fine. |
| VM architecture | **x64**. ⚠️ Not Arm64. |
| Size | Click **"See all sizes"** → search **`B2s`** → pick **Standard_B2s** (2 vCPUs, **4 GiB RAM**, about $30/month). |
| | If B2s is "not available in this region", try **Standard_B2ms** (8 GiB, about $60/month; credit still lasts more than a month), or change region. **Don't pick anything under 4 GiB RAM**: ClickHouse, Redpanda and Postgres won't fit. |
| Authentication type | **SSH public key** |
| Username | `azureuser`. ⚠️ Keep exactly this. |
| SSH public key source | **Use existing public key** |
| SSH public key | Paste this **exact single line** (Claude already generated the key pair on your Mac): |

```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOrwVIKVEcVCSjG5MniMpfE8ZYfJYVt7h8CSTYsR8iqr redline-deploy
```

| Field | Value |
|---|---|
| Public inbound ports | **Allow selected ports** |
| Select inbound ports | Tick **SSH (22)**, **HTTP (80)** and **HTTPS (443)**. Ignore the warning about port 22. |

### Tab "Disks"

| Field | Value |
|---|---|
| OS disk size | Change from default to **64 GiB**. The Docker images and databases need room. |
| OS disk type | **Standard SSD** (cheaper than Premium and fine for us) |
| Delete with VM | ✅ ticked |

### Tab "Networking"

Leave the defaults. Just check that:
- **Public IP** shows **(new) redline-vm-ip**
- **NIC network security group** = **Basic**, with ports **22, 80, 443** listed
- ✅ **Delete public IP and NIC when VM is deleted** is ticked

### Tab "Management"

| Field | Value |
|---|---|
| **Enable auto-shutdown** | ⚠️ **UNTICK this.** If it's on, the VM switches itself off at 7 PM and your live URL dies, possibly during the demo. |

### Tabs "Monitoring", "Advanced", "Tags"

Leave the defaults.

### Review + create

Click **Review + create** → wait for "Validation passed" → **Create**. It takes about 2 minutes. When it says **"Your deployment is complete"**, click **Go to resource**.

---

## 3. Give the VM a free domain name (3 min)

1. On the VM's **Overview** page, find **Public IP address** (for example `20.193.x.x`). **Write it down.**
2. Click the IP address link. It opens the **Public IP resource** (`redline-vm-ip`).
3. In the left menu click **Settings → Configuration**.
4. Make sure **Assignment** is **Static**. If it says Dynamic, switch it to Static. Otherwise the IP can change when the VM restarts.
5. In **DNS name label (optional)**, type a unique name, for example: `redline-devops`. Use lowercase letters, digits and hyphens. If it's taken, add your initials: `redline-devops-ag`.
6. Click **Save** at the top.
7. Under the box you'll now see your full domain, for example:
   **`redline-devops.centralindia.cloudapp.azure.com`**
   **Write it down. This is your live application URL.** Claude will set up free HTTPS on it.

---

## 4. Quick check that the VM is reachable (2 min)

Open **Terminal on your Mac** and run (replace with your IP):

```bash
ssh -i ~/.ssh/redline_deploy azureuser@<YOUR_PUBLIC_IP> "echo VM OK && free -h"
```

- If it asks *"Are you sure you want to continue connecting?"*, type `yes`.
- ✅ You should see `VM OK` and a memory table showing about **3.8Gi** (B2s) or **7.7Gi** (B2ms) total.
- ❌ If it hangs or says "Connection timed out", go to the VM → **Networking → Network settings** and check there's an inbound rule allowing port 22.
- ❌ If it says "Permission denied (publickey)", the SSH key was pasted wrongly in step 2. Go to the VM → **Help → Reset password** → mode **"Reset SSH public key"** → username `azureuser` → paste the key line again → **Update**.

You don't need to install anything on the VM. **Claude installs Docker and everything else.**

---

## 5. GitHub: update the secret (3 min)

1. Go to **https://github.com/uh-bhinav/RedLine/settings/secrets/actions**
2. Find **`GEMINI_API_KEY`** → click the ✏️ pencil → paste your **new** Gemini key → **Update secret**.

That's the only secret you need to touch. Claude creates the rest itself with the GitHub CLI: the SSH deploy key, the server address, the JWT secret and the database passwords. The new Gemini key reaches the server automatically during each deploy, so you never have to copy it onto the VM.

---

## 6. GitHub: teammates (5 min, mostly messaging them)

Your repo already has these collaborators with **write** access:

| GitHub user | Role |
|---|---|
| `uh-bhinav` (you) | admin |
| `arjunpatil0` | write |
| `AbhishekLGowda05` | write |

What's going to happen: PRs into `main` will need **1 approving review from someone other than the PR author**. So:

1. **Message both teammates now** and tell them:
   - Accept the repo invite if they haven't (github.com/notifications).
   - Over the next few hours they may get a request to **review and approve a PR**. They open the PR → **Files changed** → **Review changes** → **Approve** → **Submit review**.
   - **Tomorrow during the demo**, one of them needs to be online with their phone or laptop to approve a PR live. That's the most convincing demo. As a backup, Claude will also show you how to have a teammate approve beforehand.
2. Nothing to click in settings. Claude sets up branch protection.

> Note: as repo admin you can technically override protection. We'll leave that switched on as a safety net for the demo, but don't use it in front of the panel.

---

## 7. Decisions already made (so you know what Claude will do)

- **Branches:** `main` is way behind, so Claude **fast-forwards `main` to your current branch** (`feat/reliability-on-phase2`). That's a clean move with no conflicts, because `main` has nothing your branch lacks. Then `dev` is created from it. From then on the flow is `feature/*` → PR → `dev` → PR → `main` → auto-deploy.
- **Loose files** (presentation docs, screenshots, scripts, this file): all committed to the current branch first.
- **CI tool:** **GitHub Actions only**, as the single tool.
- **CI on every PR** (to `dev` and to `main`): lint and test integrity, unit tests, integration tests, **ML model validation** (runs the rag-agent eval suite against Gemini and fails the PR if the pass rate, cost or latency gate fails), dashboard build, and Docker build plus security scan.
- **Deploy:** on every merge to `main`, GitHub Actions builds the images, pushes them to GitHub Container Registry, SSHes into your Azure VM, runs `docker compose`, runs database migrations, health-checks the live URL and rolls back if that fails. You'll see it under the repo's **Environments → production** with the live link.
- **HTTPS:** free and automatic (Caddy + Let's Encrypt) on your `cloudapp.azure.com` domain.
- **Kubernetes/Helm:** stays in the repo as "future scaling work", but isn't used for the live deploy. It's too risky to set up in one day.

---

## 8. After the presentation (don't forget)

To stop spending credit: **Azure portal → Virtual machines → redline-vm → Stop**. A stopped (deallocated) VM costs almost nothing. The IP stays because it's static. Click **Start** to bring it back.

---

## ✅ Hand-off message: send this to Claude when done

Copy, fill in the values and send:

```
Done with setup.
- VM public IP: <e.g. 20.193.x.x>
- Domain: <e.g. redline-devops.centralindia.cloudapp.azure.com>
- VM size: <B2s or B2ms>
- ssh check (step 4): worked / didn't work (paste error)
- GEMINI_API_KEY secret updated: yes
- Teammates informed & available to approve: <who>
```

### Checklist

- [ ] 1. Azure for Students is active
- [ ] 2. VM `redline-vm` created (Ubuntu, x64, ≥4 GiB, user `azureuser`, the given SSH key, ports 22/80/443, 64 GiB disk, **auto-shutdown OFF**)
- [ ] 3. Public IP set to **Static** and DNS label set; domain written down
- [ ] 4. `ssh -i ~/.ssh/redline_deploy azureuser@<IP>` prints `VM OK`
- [ ] 5. `GEMINI_API_KEY` GitHub secret updated
- [ ] 6. Teammates told to accept the invite and stand by to approve PRs
