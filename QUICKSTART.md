# Quick Reference: Environment Variables

Copy this to your fps.ms panel → Startup → Variables section:

## ✅ Required (Bot Won't Start Without These)

```
DISCORD_BOT_TOKEN=your_bot_token_here
DISCORD_CHANNEL_ID=1303476282813841498
```

## ⭐ Recommended (For Wise Sayings Storage)

```
GITHUB_TOKEN=ghp_yourGitHubPersonalAccessToken
GITHUB_REPO=yourusername/yourreponame
GITHUB_FILE_PATH=user_wise_sayings.txt
```

## 🔧 Optional

```
WISE_WORDS_ADMIN_USER_ID=1267409818834964515
```

---

## How to Get Each Value

### DISCORD_BOT_TOKEN
1. https://discord.com/developers/applications
2. Your app → Bot → Reset Token
3. Copy token

### DISCORD_CHANNEL_ID
1. Discord → User Settings → Advanced → Developer Mode ON
2. Right-click channel → Copy ID

### WISE_WORDS_ADMIN_USER_ID
1. Discord → Developer Mode ON
2. Right-click your username → Copy User ID

### GITHUB_TOKEN
1. GitHub → Settings → Developer settings
2. Personal access tokens → Tokens (classic)
3. Generate new token (classic)
4. Check `repo` scope
5. Generate → Copy token

### GITHUB_REPO
Format: `username/reponame`
Example: `Bianca-Alexandru/CantinaBot`

---

## Files to Upload to fps.ms

1. `CantinaBot.py`
2. `requirements.txt`
3. `Procfile` (if needed)

**DO NOT upload:**
- `.env` (use panel variables instead)
- `__pycache__/`
- `.git/`

---

## After Setup

Run the bot and check logs for:
```
✅ Logged in as CantinaBot#1234
✅ Synced X slash commands
🕒 Auto menu timer initialised. Next auto menu attempt at...
ℹ️ Loaded X wise sayings from GitHub
```

If you see these, you're all set! 🎉
