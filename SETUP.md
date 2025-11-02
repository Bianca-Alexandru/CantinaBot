# CantinaBot Setup Guide 🍽️

## For fps.ms / Pterodactyl Hosting

### Required Files to Upload
- `CantinaBot.py` - Main bot file
- `requirements.txt` - Python dependencies  
- `Procfile` - Startup configuration (if your host uses it)

### Environment Variables Setup

Go to your server panel → **Startup** tab → **Variables** section and add:

#### Required Variables:
```
DISCORD_BOT_TOKEN = your_bot_token_here
DISCORD_CHANNEL_ID = 1234567890123456789
```

#### Optional (for persistent wise sayings):
```
WISE_WORDS_ADMIN_USER_ID = your_discord_user_id
GITHUB_TOKEN = ghp_yourGitHubTokenHere
GITHUB_REPO = yourusername/yourreponame
GITHUB_FILE_PATH = user_wise_sayings.txt
```

### GitHub Storage Setup (Recommended)

**Why?** Store wise sayings in GitHub instead of using hosting storage (which is limited/expensive).

**Steps:**
1. Create a GitHub repo (can be private)
2. Go to GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic)
3. Click "Generate new token (classic)"
4. Give it a name like "CantinaBot Storage"
5. Check the `repo` scope
6. Generate and copy the token
7. Add to your hosting panel env vars:
   - `GITHUB_TOKEN` = your token
   - `GITHUB_REPO` = `yourusername/yourrepo`

The bot will automatically create `user_wise_sayings.txt` in your repo and update it when users add wise sayings!

### Discord Bot Setup

1. Go to https://discord.com/developers/applications
2. Create New Application
3. Go to Bot section → Add Bot
4. Enable these intents:
   - **Message Content Intent** ✓
   - Presence Intent (optional)
   - Server Members Intent (optional)
5. Copy bot token → paste into `DISCORD_BOT_TOKEN` env var
6. Go to OAuth2 → URL Generator:
   - Scopes: `bot`, `applications.commands`
   - Bot Permissions: Send Messages, Attach Files, Add Reactions, Read Messages
7. Use generated URL to invite bot to your server

### Get Channel ID

1. In Discord: User Settings → Advanced → Enable Developer Mode
2. Right-click the channel where you want menus posted → Copy ID
3. Paste into `DISCORD_CHANNEL_ID` env var

### Commands

**Menus:**
- `/meniu` - Gaudeamus menu (auto-posts at 11:30 AM Romania time)
- `/meniu-titu` - Titu Maiorescu menu
- `/meniu-aka` - Akademos menu

**Wise Words (stored in GitHub!):**
- `/wise-words` - Random wise saying
- `/add-wise-words <text>` - Add new saying (auto-saved to GitHub)
- `/delete-wise-words [index]` - Manage sayings (admin only)

**Fun:**
- `/praise` - Praise cantina-chan
- `/insult` - Be mean (don't)
- `/phaidei-say-gex` - Random images

## Troubleshooting

### Exit Code 137 / Process Killed

**Problem:** Out of memory during pip install  
**Solution:** Increase server RAM or contact support

### Wise Sayings Don't Persist

**Problem:** No GitHub storage configured  
**Solution:** Set up GitHub storage (see above)

### Auto-Posting Not Working

Check:
- Bot is online
- `DISCORD_CHANNEL_ID` is correct
- Bot has Send Messages + Attach Files permissions
- Check logs for "Auto menu timer initialised" message

## Security Warning ⚠️

**NEVER** share or commit:
- Your `DISCORD_BOT_TOKEN` 
- Your `GITHUB_TOKEN`

If leaked, regenerate them immediately!

The `.env.example` file is safe to commit (it has placeholder values only).
