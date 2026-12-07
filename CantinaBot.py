import html
import json
import logging
import re
import os
import random
from pathlib import Path
import base64
from aiohttp import web

import discord
from discord import app_commands
from discord.ext import commands
import requests
import asyncio
from io import BytesIO
import fitz  # PyMuPDF
import urllib3
from zoneinfo import ZoneInfo

from dataclasses import dataclass
from datetime import datetime, timedelta, date, time
from typing import Callable, List, Optional, Sequence, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("cantina_bot")

# Suppress InsecureRequestWarning
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# =====================
# CONFIG
# =====================
TOKEN_ENV_VAR = "DISCORD_BOT_TOKEN"
CHANNEL_ID_ENV_VAR = "DISCORD_CHANNEL_ID"
WISE_WORDS_ADMIN_ENV_VAR = "WISE_WORDS_ADMIN_USER_ID"  # Set this to the Discord user ID allowed to manage wise sayings
GITHUB_TOKEN_ENV_VAR = "GITHUB_TOKEN"
GITHUB_REPO_ENV_VAR = "GITHUB_REPO"  # format: "owner/repo"
GITHUB_FILE_PATH_ENV_VAR = "GITHUB_FILE_PATH"

TOKEN = os.environ.get(TOKEN_ENV_VAR)
if not TOKEN:
    raise RuntimeError(
        "Missing Discord token. Set the DISCORD_BOT_TOKEN environment variable before running the bot."
    )

try:
    CHANNEL_ID = int(os.environ[CHANNEL_ID_ENV_VAR])
except KeyError as exc:
    raise RuntimeError(
        "Missing channel ID. Set the DISCORD_CHANNEL_ID environment variable before running the bot."
    ) from exc
except ValueError as exc:
    raise RuntimeError(
        "Invalid DISCORD_CHANNEL_ID value. It must be an integer."
    ) from exc

_wise_words_admin_raw = os.environ.get(WISE_WORDS_ADMIN_ENV_VAR)
if _wise_words_admin_raw is None:
    WISE_WORDS_ADMIN_USER_ID: Optional[int] = None
    logger.warning(
        "Wise words admin not configured. Set %s to enable /delete-wise-words.",
        WISE_WORDS_ADMIN_ENV_VAR,
    )
else:
    try:
        WISE_WORDS_ADMIN_USER_ID = int(_wise_words_admin_raw)
        logger.info("Wise words admin user configured: %s", WISE_WORDS_ADMIN_USER_ID)
    except ValueError as exc:
        raise RuntimeError(
            "Invalid WISE_WORDS_ADMIN_USER_ID value. It must be an integer."
        ) from exc

# GitHub configuration for wise sayings storage
GITHUB_TOKEN = os.environ.get(GITHUB_TOKEN_ENV_VAR)
GITHUB_REPO = os.environ.get(GITHUB_REPO_ENV_VAR)
GITHUB_FILE_PATH = os.environ.get(GITHUB_FILE_PATH_ENV_VAR, "user_wise_sayings.txt")

if GITHUB_TOKEN and GITHUB_REPO:
    logger.info("GitHub storage configured for wise sayings: %s/%s", GITHUB_REPO, GITHUB_FILE_PATH)
else:
    logger.warning("GitHub storage not configured. Wise sayings will only persist in memory.")

ROMANIA_TZ = ZoneInfo("Europe/Bucharest")

OPEN_TIME = time(hour=11, minute=30)
DEFAULT_CLOSE_TIME = time(hour=14, minute=45)
TITU_CLOSE_TIME = time(hour=18, minute=45)

BASE_PDF_URL = "https://www.uaic.ro/wp-content/uploads"

PRAISE_GIF_URL = "https://tenor.com/view/noni-itayuwuji-phainon-dance-honkaistarrail-phainon-chibi-gif-318861480241854034"
INSULT_GIF_URL = "https://tenor.com/view/phainon-noni-itayuwuji-phainon-honkaistarrail-phainon-chibi-cry-gif-14390704413906512030"
WISE_WORDS_GIF_URL = "https://tenor.com/view/phainon-kitty-cute-dance-cat-gif-7410832384021952970"

PRAISE_RESPONSES = [
    "yayyy thank you >w< :3c",
    "yippiee yippiee yippiee ฅ^•ﻌ•^ฅ",
    "aww you're too nice /ᐠ ˵> ⩊ <˵マ",
    "hehe thamks ≽(•⩊ •マ≼",
]

INSULT_RESPONSES = [
    "sowwyyy /ᐠ ◞ ᆺ ◟マ",
    "oh so that's how it is /ᐠ - ˕ -マ ᶻ 𝗓 𐰁",
    "i'm trying my best /ᐠ ･᷄ ︵ ･᷅マ",
    "i-i'll do better /ᐠ •̥ ﻌ •̥ ᐟマ",
    "FRICK YOU"
]

WISE_SAYINGS = [
    "You cannot change what you refuse to confront.",
    "Sometimes good things fall apart so better things can fall together.",
    "Don’t think of cost.  Think of value.",
    "No matter how many mistakes you make or how slow you progress, you are still way ahead of everyone who isn’t trying.",
    "The only way to do great work is to love what you do.",
    "Success is not final, failure is not fatal: It is the courage to continue that counts.",
    "Making one person smile can change the world – maybe not the whole world, but their world.",
    "The fool doth think he is wise, but the wise man knows himself to be a fool.",
    "Even a broken clock is right twice a day.",
    "A journey of a thousand miles begins with a single step.",
    "Even a humble soup can warm the coldest evening.",
    "A shared meal tastes twice as good.",
    "It is better to remain silent at the risk of being thought a fool, than to talk and remove all doubt of it.",
    "Patience is the secret ingredient in every great stew.",
    "The only true wisdom is in knowing you know nothing.",
    "Count your age by friends, not years. Count your life by smiles, not tears.",
    "May you live every day of your life.",
    "meow meow meow meow",
    "lucky message!",
    "Any fool can know. The point is to understand.",
    "The secret of life, though, is to fall seven times and to get up eight times.",
    "The unexamined life is not worth living.",
    "Yesterday I was clever, so I wanted to change the world. Today I am wise, so I am changing myself",
    "The best way out is always through.",
    "Happiness depends upon ourselves.",
    "We are what we repeatedly do. Excellence, then, is not an act, but a habit.",
    "The mind is everything. What you think you become.",
    "yea!",
    "frick you",
    "Let no man pull you so low as to hate him.",
    "Do what you can, with what you have, where you are.",
    "You miss 100% of the shots you don’t take.",
    "The greatest wealth is to live content with little.",
    "The best way to predict the future is to create it.",
    "please help me theyre keeping me captive in this discord bot /ᐠ •̥ ﻌ •̥ ᐟマ",
    "i am suffering /ᐠ •̥ ﻌ •̥ ᐟマ",
    "The root of suffering is attachment.",
    "Happiness is not something ready made. It comes from your own actions.",
    "In the middle of difficulty lies opportunity.",
    "Life is really simple, but we insist on making it complicated.",
    "The only limit to our realization of tomorrow will be our doubts of today.",
    "Do not dwell in the past, do not dream of the future, concentrate the mind on the present moment.",
    "The best revenge is massive success.",
    "The only thing necessary for the triumph of evil is for good men to do nothing."
    "Early to bed and early to rise makes a man healthy, wealthy, and wise.",
    "An unexamined life is not worth living.",
    "To be yourself in a world that is constantly trying to make you something else is the greatest accomplishment.",
    "If you tell the truth, you don't have to remember anything.",
    "We accept the love we think we deserve.",
    "It is better to be hated for what you are than to be loved for what you are not.",
    "I have not failed. I've just found 10,000 ways that won't work",
    "Be the change that you wish to see in the world.",
    "In three words I can sum up everything I've learned about life: it goes on.",
    "Live as if you were to die tomorrow. Learn as if you were to live forever.",
    "That which does not kill us makes us stronger.",
    "The journey of a thousand miles begins with one step.",
    "You must be the change you wish to see in the world.",
    "What we think, we become.",
    "All that we are is the result of what we have thought."
]

USER_WISE_SAYINGS: list[str] = []
USER_WISE_MESSAGE_LOOKUP: dict[int, str] = {}

MAX_WISE_SAYINGS_LIST_CHARS = 1500

PHAIDEI_IMAGE_LINKS: list[str] = [
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426278167114678384/pathetic-phainon-being-jealous-of-himself-v0-xpgtyeojmg8f1.png?ex=68eaa48e&is=68e9530e&hm=34a534c920329da53128cc8709835eb51c35871034508d5676b4dd2a0b683bf6&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426279277808193658/mydeis-biggest-fan-v0-d4n9qnckkjqe1.png?ex=68eaa596&is=68e95416&hm=f91e927bf5c43130bbcc7cff7712bb7e23f9760109b40f25e2d602a50e53b7f4&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426279550693937243/alt-view-v0-mr9wzq180mme1.png?ex=68eaa5d7&is=68e95457&hm=eda45c764bc25f33d6d5d7d6e156cd999f2ac82de6bafb7e0013c4a9c1210631&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426279644700872726/qb74eub0fk0f1.png?ex=68eaa5ee&is=68e9546e&hm=fde88b6be26d5420aada0eb5aa92720c476143303828b10006cb3fd257e28fdd&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426282565609853089/sleep-disruptions-v0-7nijmbgo85if1.png?ex=68eaa8a6&is=68e95726&hm=9abda5152c4f3faec449aa5822a1086e8b9f66c02d3618ac3ff557281a6f6c60&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283068359971006/their-first-meeting-v0-iwkmjs9cuq0f1.png?ex=68eaa91e&is=68e9579e&hm=791878cf33b26e421325593f1de4349dcd7acc20d03e155d7bb9e907dbc2cdbc&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283222395916348/theyre-multiplying-v0-9d2giifg6b8f1.png?ex=68eaa943&is=68e957c3&hm=608ad13ce6a479749e83301ffc7cabd64b5c08ab470af50725ef31f76deff1f7&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283463677575178/two-people-on-a-trip-got-lost-v0-iz6hzm5jttte1.png?ex=68eaa97c&is=68e957fc&hm=9d83e8a551d153cf196cac087ff92d0db24cad63dfe91876c5dbc88ae05adfc9&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283548582875206/CA96-v0-rkud309z2fze1.png?ex=68eaa991&is=68e95811&hm=a8e14496296a7121d87fdf25d86700325dcdd8cff27fcb291fe2f85d1b0449a2&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283649220874410/to-hold-you-once-again-v0-7tr6bf7zuabf1.png?ex=68eaa9a9&is=68e95829&hm=9cc33cff8fd2eb62660f1e5cbb21d2b51f85aa65e98f3a61efc944f53169fd12&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426283896072310935/someone-save-hyacine-v0-rlge850316kf1.png?ex=68eaa9e3&is=68e95863&hm=dc31b3a66953a79adbefe2cd992b26b63eb774344165a81e1f5fb6f7574304ac&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426284125437952070/phainon-v0-qfld4rnl0cke1.png?ex=68eaaa1a&is=68e9589a&hm=eafd7f324b2c8481208c4c626cdcc3ed27bd11c29766022b74f6623807636752&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426284353998291144/just-two-friends-trying-to-sleep-together-v0-rzs06zz9y5re1.png?ex=68eaaa51&is=68e958d1&hm=f74154160daafa5ab09750a7543814a6a8df7287cdfa17ddcbe23f5df6ecb27e&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426284475565736006/5rkt1yle6thf1.png?ex=68eaaa6e&is=68e958ee&hm=2f7a74d02efcfe61aaca033c45b1ca4992fdaef1e3c099fe60ae24440b3d2b0d&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426284620768608518/nqteielk7n8f1.png?ex=68eaaa90&is=68e95910&hm=fc4ba134311486611194306ecf5be29063b3392504efedaafafc7de81461e35c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426284788796362793/best-ship-on-x-v0-8wcrz4k62boe1.png?ex=68eaaab8&is=68e95938&hm=fc2b98469ddabd7758a4ec2710dc857e32868218d873782050bb7e3d3396c644&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285176559894698/oh-to-be-that-chimera-v0-32hmr3dq9a1f1.png?ex=68eaab15&is=68e95995&hm=2b2e4fc990f9d6207014c252ec050cbe34ee22ce2f08ecf472d26a77e401c7d0&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285257421881375/summer-E383ABE3838A-v0-z7l0vxc1yxve1.png?ex=68eaab28&is=68e959a8&hm=bddedbde309943218b7413e28f5dcbfc01286ec5be8f061fe748975299d11259&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285338342461542/axq9rzhb4rgf1.png?ex=68eaab3b&is=68e959bb&hm=d00ac56cb5fadd759207c73eea5056240f30340720c3886d225f1e8bbfaa629e&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285446450642945/he-tried-v0-zpto3mgj7noe1.png?ex=68eaab55&is=68e959d5&hm=eb9c1de215de78781d5bcf511e92b7ce60ede1d02ae79d45fc2f464cd30d5b24&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285592538251275/o5n91q7h6sff1.png?ex=68eaab78&is=68e959f8&hm=bbcb023d3cea7b69d49919679d7d249767475b7589fad7e6abe4cf8c5f963f73&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285697991573514/phainon-is-one-of-us-only-woman-will-understand-v0-cc4h244pupaf1.png?ex=68eaab91&is=68e95a11&hm=822b59eb4df11c378c46659a2734ee414df92f8161d468cc43410977cbc77a52&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285808364683406/jg32s3gqwswe1.png?ex=68eaabab&is=68e95a2b&hm=0514a575ce6dba3b28f0321cbde4acecf5fb7eaff8734423f82d21897fa19585&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426285908914864190/hey-thats-my-meat-v0-crh5a3zv1shf1.png?ex=68eaabc3&is=68e95a43&hm=a49eb453e1cdf6de9381fb35388bf58b1cc7feede3a83cb8b5e14d68a26b7ab5&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286091840786473/i-heard-peak-romance-looks-like-this-v0-k1z0ek615anf1.png?ex=68eaabef&is=68e95a6f&hm=d3006ca898b2dfa6ead60bab5e06721c81903bd5144b60872299823b20720306&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286179531362504/on-a-date-v0-lkbby1rd0xee1.png?ex=68eaac04&is=68e95a84&hm=062178aab90bc5016c575319e3860e8d8e67deb137483875d422430ade1632c3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286303355342980/phaidei-v0-xuyedxioense1.png?ex=68eaac21&is=68e95aa1&hm=b74ec4c235c354ed91fb5454d670b45a439c79961b44e7443273b7abf34c3635&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286820387192832/greek-men-learn-how-to-selfie-on-twt-v0-i10dgj2njoee1.png?ex=68eaac9d&is=68e95b1d&hm=8a4e93cd4c548357454b99b529a51bd38fb23f75fd26d1557ca9f264040ce746&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286932060536965/a-waltz-very-romantic-v0-lo02iidysv0f1.png?ex=68eaacb7&is=68e95b37&hm=10727e8a77badf3f91f9db67aa5f2f69526d52909fa9e9466532d5b75cea9ef3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426286984501919834/phainon-v0-7y4bo55xzljf1.png?ex=68eaacc4&is=68e95b44&hm=7979dcea00f6c0fededc6cf7e18d4612548eab4806aa13709c00a5fe9cddf531&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287124759580682/lqj6pfjjtsgf1.png?ex=68eaace5&is=68e95b65&hm=95e985245d7f40d23d3d5437ddfffd1319f0a125a676e93dcd8f622dfd118cce&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287155331731621/5a8mi52ktsgf1.png?ex=68eaacec&is=68e95b6c&hm=1cc1ba920a440b84e79f77c313cbe3dd95a383c384756e145ef3cebe7ba7f3fc&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287269567922276/here-they-go-again-v0-ar5no8lwmbve1.png?ex=68eaad08&is=68e95b88&hm=c3448e7dbabcf679d0306a67c598fdf78d5254a07ffc15e123ecfa07e7640a32&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287475520831488/whatever-you-say-phainon-artist-on-twt-v0-mxu8fx9moeue1.png?ex=68eaad39&is=68e95bb9&hm=b93c53df0d452721708191f8621e8118509e398ac3f99e7aac0218f720b57afd&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287567606648862/comfort-v0-acgorxbqvpkf1.png?ex=68eaad4f&is=68e95bcf&hm=4c1793cea466fe401b850f21f04d1151c866b2bcfacaa9673d29f4eef1514ca0&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287678504173598/some-phaicest-v0-6lt7n9dtql9f1.png?ex=68eaad69&is=68e95be9&hm=1e63f5ba86cd1c55282dc7674cac4a0210b74f31de0ea201c24acd175462b4e2&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287773526266027/rp9h0rnq3b6f1.png?ex=68eaad80&is=68e95c00&hm=c21fd57bece907e15b5fac25fd00434f12a376588f6d46e5acf016acbd131346&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426287883249258608/phaidei-v0-h86edqrxwzne1.png?ex=68eaad9a&is=68e95c1a&hm=fa26fdfb64e54a06abde1dfb9fa6e89c2b6eb5ceb1d8781c25b71c4786c14d79&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288195661987850/phaidei-v0-o09m736vy8te1.png?ex=68eaade4&is=68e95c64&hm=6993e4e06b0ab9813b4b499fcd78fb51f95f830d337ffac8800fd929162965bc&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288285944250547/phainon-living-his-dream-life-v0-l0iem7d9flye1.png?ex=68eaadfa&is=68e95c7a&hm=c11eeea806d4373e46331fc25b5e2eecbd370e29ecde1ca1702d64102b5e10c3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288326750503185/phainon-living-his-dream-life-v0-bwx6dvr9flye1.png?ex=68eaae04&is=68e95c84&hm=89d4476231c8d9cf2fd5937814b78b784d267d8de07f5acf0271ea2bd6f9ae79&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288462528778373/question-v0-zlhmg8wiooee1.png?ex=68eaae24&is=68e95ca4&hm=dc11a28c1cdd47068d099ba05b97a88f12f0f1df3a3cd650e18fa6e68a83503b&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288527481769996/cafC3A9-au-v0-vvf48zg65zkf1.png?ex=68eaae34&is=68e95cb4&hm=d40d07cc88f6cc0e721e11b252a01e544e69f985b6d44a52a8d15dd8b28f09f3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426288786869846127/valid-reaction-v0-hross27fw13f1.png?ex=68eaae71&is=68e95cf1&hm=d87626a56ea8493a601860af22335b4212eba2a2a6e377b195fc2581e166dde1&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289005871235274/phaidei-v0-imvcuwluxrfe1.png?ex=68eaaea6&is=68e95d26&hm=40ab4829110f2fa694585fae78c1a9700db7ad0e6a990b648e20b502c709938c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289137152950326/the-grab-i-by-E698AFE5B7A7E4B990E590B1E59694-v0-vg298tugjgqe1.png?ex=68eaaec5&is=68e95d45&hm=2f13dc2abb3f82b81d84a25ad3564431ef509177c4ccef303561c75205888262&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289174335717486/canon-phaidei-v0-1v1xv7lrk2se1.png?ex=68eaaece&is=68e95d4e&hm=44396c70c5467a5da48a79e352991f71441316eb147f8d69fd8c88393adcb170&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289202936676523/happy-white-day-v0-yq2pjhkwfhoe1.png?ex=68eaaed5&is=68e95d55&hm=a1bfcdac73303de5c0f19199ddf6c0e0d8655e5c144b85b5043c0de17989fb0a&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289283915976775/soulmates-v0-31ctwv6kqehf1.png?ex=68eaaee8&is=68e95d68&hm=e15e66d98d61b57c3122d2450651821437b8ccb35252dafab6272f3941c0cf57&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426289315142565978/its-a-date-v0-2xa2lhx0p36f1.png?ex=68eaaeef&is=68e95d6f&hm=adb0ab0821aafced9a8661fe22526b9170b92e0dbf3c44697c8399417cd8cce3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426298715546718431/mydeianaxaphainon-threesome-v0-aok3ioylhzcf1.png?ex=68eab7b1&is=68e96631&hm=4aa1f1f25076d2edc4d968cb8a003a2f5dd3459d5a7645508515753818df5e91&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426298821247238194/twice-a-day-v0-840e0gb1u0cf1.png?ex=68eab7ca&is=68e9664a&hm=c084173c44cbd20b7f6a908a24d02e4747aa3468554b5f7fcac39535e6d13fbf&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426298909436805311/pathetic-phainon-being-jealous-of-himself-v0-xpgtyeojmg8f1.png?ex=68eab7df&is=68e9665f&hm=4ca6918b632047a93b9767d5259b16868d523cf94bebd41c4eca3de42ba2c3ae&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426298986330849433/what-happened-in-reality-v0-n20jkhc3d0ne1.png?ex=68eab7f1&is=68e96671&hm=85526b11d093b3835a29932cb3c0ffbbf15b49dc10ab7719933f5517f7497264&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299051636166676/sword-fight-v0-7al1ssb5xxse1.png?ex=68eab801&is=68e96681&hm=72a87b56ae2ccbf237254a88f1c78e360c250ea92716ea417920f3f19fe7a160&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299143407669248/phaidei-very-explicit-v0-7bmga0n8737f1.png?ex=68eab817&is=68e96697&hm=52414c126ab89ab8d3e5fff16c5ef36591bc3954f226c71d1f166b27467607eb&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299362765443072/same-phainon-same-v0-kzslmq38okfe1.png?ex=68eab84b&is=68e966cb&hm=b807cd2483d3fed1237d7785618f0856a6c6985d5811b007d66cc5e056c1597c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299429681627241/high-quality-muscles-are-soft-v0-ucatx83l3j1f1.png?ex=68eab85b&is=68e966db&hm=16cf233cb4f37c079c3ad4d6d7aafc50d3feb71b66cfd5009dc1c2bee0651f23&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299571868405820/rockstar-mydei-noticing-fan-phainon-in-the-front-row-and-v0-vq6m7m3a5d4f1.png?ex=68eab87d&is=68e966fd&hm=7f9aa5dc93f2f484d607dc57d234f4918f142905e081b302f008446456d0ea48&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299638969008331/the-trio-if-they-grew-up-together-v0-duzo2i7r68le1.png?ex=68eab88d&is=68e9670d&hm=51c797da4f0e67351c5b9eade662fb4e743c398bf39aabf818d7b6b3457188ce&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299699316396122/they-seem-to-be-very-good-friends-v0-cfs27i45f3me1.png?ex=68eab89b&is=68e9671b&hm=e3cdede7b49ec55aa284da2ce4d2519e4872ab8e196f1bb6a7348e6f7b5938b6&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299761044099133/the-memory-concentration-here-is-too-high-v0-git0qhy9lmmf1.png?ex=68eab8aa&is=68e9672a&hm=a1142fc573edaa242cf1fd0cbbd53ad0584dcfca7852f30dad03266d3141250d&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299847249629286/when-he-fucks-like-a-top-but-whimpers-and-cries-like-a-v0-hcir5dz8nb5f1.png?ex=68eab8be&is=68e9673e&hm=ab5e20eb19216bb25c5056d8c56ebfc47b66693274bc7e3c0126cec5e40d0bb3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299928849813514/phaidei-v0-lfmoa7hrotle1.png?ex=68eab8d2&is=68e96752&hm=8ab893fac3b6dea67ff1fdf698cf6494011763cab492be033d9818599a808d89&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426299994855702668/wrong-answer-v0-l4phyzwvykcf1.png?ex=68eab8e2&is=68e96762&hm=758a8dd4551b0462a248daad4be0a66ba3d705eda29b676e6f6f9daf1498463e&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300055375183933/2x434ivh9dbe1.png?ex=68eab8f0&is=68e96770&hm=da8e695e3e2d5b0628eb2688c5d4338c8005db46b942f60523552996f433553a&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300161495404794/myphai-explicit-v0-pwyebbpecwaf1.png?ex=68eab909&is=68e96789&hm=c082773c5b87d46528b1229e86ebd8b0affb20f211a4df9d92f756be8cde136b&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300242340478986/can-he-handle-all-that-v0-wbieili1ixif1.png?ex=68eab91d&is=68e9679d&hm=7dec52e51d21b3c6ff828cf0c4eb31a8d43df7ba9cc8c9f6dd02708d6ac24f24&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300327690502235/phaidei-v0-097aj4w3i9de1.png?ex=68eab931&is=68e967b1&hm=4cbcbc2dd6052a64f79da1b21eb55081d32cadcce8df034e03d52ad3160a02bd&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300350247473353/pwpq2deuetbf1.png?ex=68eab936&is=68e967b6&hm=c308233362dffa7bf1f65d204c353655647a599f750c4b76cdb371135a502e82&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300470703427674/phaidei-v0-cjmuiz3t1bye1.png?ex=68eab953&is=68e967d3&hm=6c406554e850bdc0345b3e91022c1ad233942b9b90150d8c43f01c8f78d35293&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300555583684618/that-thing-at-11-pm-v0-metu7bh0oucf1.png?ex=68eab967&is=68e967e7&hm=9fe566a3bc094c6d423d2eb7ff9ff183faaf226cd91ffd3ab4d861b9435426b6&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300644259794985/golden-hour-v0-lh68dg5092he1.png?ex=68eab97c&is=68e967fc&hm=cd8362ca0cc24dadb0c9f224fe68bc79148a8978644eed56a5d3f496960025e5&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300851747557469/stand-and-carry-explicit-v0-z3idaklr0g6f1.png?ex=68eab9ae&is=68e9682e&hm=ab97bbb86cc388cb5d91002fc68b9e19a6da272d74dd3b2d35419ac7f5100e54&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426300971620765796/phainons-always-happy-to-be-of-service-v0-wm0orb6ywkie1.png?ex=68eab9cb&is=68e9684b&hm=e1a90d9eb7b104bd9186ddbec8f6320b83fffd8685c4f0b6c31af7f6ae9fc043&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301044169769161/sparring-session-myphai-v0-0j593nv6qble1.png?ex=68eab9dc&is=68e9685c&hm=f51b32c7a7fcbbf6388d3aca6c52607f5108d3d11dfedb2ab0a2241ef8a4bf84&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301121315737620/phaidei-fighting-v0-odr8v68ks9af1.png?ex=68eab9ee&is=68e9686e&hm=92f58f227e51430a639df43b22e0aed32eb50d81e9c911c210529b7bfe94469f&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301226768666726/same-phainon-same-v0-l9fp7yiapsne1.png?ex=68eaba07&is=68e96887&hm=5d061ddb6adc73fa24bdaa6dfe8c0ae17b6313ed497537e1b78f25a71450ee8a&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301267474386955/bathing-with-your-homie-v0-k1x3tjv84p5f1.png?ex=68eaba11&is=68e96891&hm=b421bf607d3257b7a6602688b9e6891b3434b5291377f1bfef1b55068bf9844c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301308163325994/phaidei-v0-g6tfrhda448f1.png?ex=68eaba1b&is=68e9689b&hm=ca74398e48d74f26fdfaf283cd3af9e1d802a6d08f239ec5d0d879dcfd371920&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301432067526666/dont-ask-v0-hohsxlrwh3kf1.png?ex=68eaba38&is=68e968b8&hm=4e0d1e0556dc47692ca6dbdc97ed77f6e80d64371c46cbe78541c350a398a0a5&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301500241739918/nightly-routines-of-anaxa-mydei-and-phainon-v0-lv6jveqjajue1.png?ex=68eaba49&is=68e968c9&hm=e0638fb37dd553a886588d054d4511a47e13b0cd14e47d50c22ab0d234f6b3fe&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301525004783779/phaidei-v0-1d8q3gmu7dze1.png?ex=68eaba4e&is=68e968ce&hm=994d3b14f1be26b71b37ac7c56b623eaaf3f9008ce77b03f27770004f25c4c57&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301548270583989/bathmates-v0-edr2so3rnnle1.png?ex=68eaba54&is=68e968d4&hm=e153de3bf273eab34835c4cc6b1da8e90b2cbc1c7a17b808d7968ab37e61e21f&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301577362145290/excited-passenger-v0-quzjb6l0lmmf1.png?ex=68eaba5b&is=68e968db&hm=5f9b9fcda6ab7445532a745c2456dd7e29eedd0b1cb09338dc655cd7eca27f0a&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301628482453707/take-a-bath-v0-60bv7jsr744f1.png?ex=68eaba67&is=68e968e7&hm=4f2a91ab4cabfd1984d4804e18ebcfaf04456eaa4798de0aa56430fb8893ae7e&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301708685803691/phaidei-v0-cvr0nzfxap7f1.png?ex=68eaba7a&is=68e968fa&hm=f2e742ad6e9a3bc81e9493cf7ce378a443ac7d21a4a9bac5efc81f9eb58392d8&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301730534064308/today-and-forever-myphai-v0-due9kxfqxame1.png?ex=68eaba7f&is=68e968ff&hm=e33235ba6c8c99e391ad0eeefc9a9156770e5e06c0274927ff62c9c4b6f65a37&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301778311254056/wrestling-between-chrysos-heirs-credits-on-twt-v0-d1jk2utvgfje1.png?ex=68eaba8b&is=68e9690b&hm=81490a993f44e5b280334a1eca2d63262fd733705ee8cf4ffae0c896b9722bd0&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301844203765830/starting-pride-month-off-strong-with-these-two-v0-ldczonuxme4f1.png?ex=68eaba9b&is=68e9691b&hm=4d4998243a1b096f8ffd45062ceadbc69940ea7538fd300c9efd6b453b3c0660&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301901200166983/hello-hr-v0-97rg3dih0ikf1.png?ex=68eabaa8&is=68e96928&hm=fca19ebbe5c2dfb3549d0b121745ae8a41d32b6b31bd128f238bb7cd042bed9c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301939712524440/he-wants-to-try-v0-2fjkuxgc6n4f1.png?ex=68eabab1&is=68e96931&hm=ebc9ba82239f2fc5778bffb837585516b93591807d88cab0c2ac6e0ca57494a1&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426301992770211901/phaidei-donburi-rn-v0-u85xwc2i6ase1.png?ex=68eababe&is=68e9693e&hm=27a71f9258010a1d47435bd200c4da378e1ef9cfd78e066d494863e609d83dee&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302120927301633/dumb-and-dumber-v0-8sr8lgavz5te1.png?ex=68eabadd&is=68e9695d&hm=cabe613edce4df5a9a2a9df4e4cf869e73c1c122345d2e9ba3e739161699c371&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302154942976080/phaidei-bath-scene-another-angle-explicit-v0-1alm5981f4af1.png?ex=68eabae5&is=68e96965&hm=af3de475f9f17585e2672a30bbb5cc3ee232be19917b50bb94ab05c0c30ce872&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302178435268718/phaidei-v0-owy7znv73wqe1.png?ex=68eabaea&is=68e9696a&hm=44e6ccfef55104ec7945d6c63affa06d53297b6f4068527a4fa529e2311e2479&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302216309964882/phaidei-v0-fkzr9jca7zue1.png?ex=68eabaf3&is=68e96973&hm=3f8655fc565bc3cb78a9524ea054cbde3421a4eca2f31c1b10fdf0fd243ffe8b&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302277450203146/phaidei-v0-h2vt7tw2fvfe1.png?ex=68eabb02&is=68e96982&hm=ddadf0d8d91ea19a3ef59e1b4035ad3b5028a125632042d4367bd68852faa8f2&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302246400032858/can-i-have-a-taste-v0-p2jgpe41xrge1.png?ex=68eabafa&is=68e9697a&hm=4dbcf1a6ce1720f9687efab50d6630b0da8803ab629bfd50850291fb5b63c026&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302338213216299/what-they-be-doing-v0-yhnpy6nwl6re1.png?ex=68eabb10&is=68e96990&hm=e34ebb94489d4649703939ccef2aa2c81744f399c4dedc7aab637281f94f0f35&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302372056924231/myphai-v0-9sfxe6iy119f1.png?ex=68eabb18&is=68e96998&hm=1eb36d4d05152b68954f44b3281caa95d5a409c8a33b6d79e788c9f10ffd278f&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302440428273694/defeat-v0-qoelttd4tqte1.png?ex=68eabb29&is=68e969a9&hm=bec733fe3753042d2afe6e4fe8067452431d58c54daacfaa9dcd31e1b56dc041&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302498330906635/pilotnon-getting-excited-v0-wrnvmkppvmbf1.png?ex=68eabb37&is=68e969b7&hm=ac0e0b6897d571cef1b5f9a3c29bea1cd8e68ba06d6a5ae25406aa478c06fe1a&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302531591475403/myphai-v0-npeaamem98he1.png?ex=68eabb3e&is=68e969be&hm=023592145bd4e09220bd447fef06fc527d15dd4abc3aec2268eeda2d247ee864&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302564772614215/phaidei-v0-pb8l1g9yxpwe1.png?ex=68eabb46&is=68e969c6&hm=a2d165411c9a0707d123ce38400167e20f0d5b23c187a3b608a3ab6b9379243c&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302599509966878/hes-just-a-kitty-v0-ii4i41or8foe1.png?ex=68eabb4f&is=68e969cf&hm=1660ff727502757ae9546ceff159cfba1e332222de50170e83753fdb5c6af0bf&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302643785171125/distracted-driving-is-looked-down-upon-v0-x38zg4a1ahif1.png?ex=68eabb59&is=68e969d9&hm=c064e716c7d3cebeb35418b29abab8be31cf49cf4d903a7632fe1f6547ebb820&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302677985529866/phaidei-kiss-v0-h26x7fzxv79f1.png?ex=68eabb61&is=68e969e1&hm=12b988b1e733110a140e59baf9ac4f07c3581dd08229b447035f340d7601f772&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302696939589732/phaidei-v0-rw1iimllma2f1.png?ex=68eabb66&is=68e969e6&hm=73b79bea4f689288c3c860b7804b7d642b9d1b2ba1c153b832885be4093b3b07&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302718661623878/phaidei-v0-fek8nhbvzjse1.png?ex=68eabb6b&is=68e969eb&hm=85dc1632c501511adc420f83346d0a39466189e99962981282156d3e5f353a37&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302747183157268/he-lost-v0-jwqp45ydubve1.png?ex=68eabb72&is=68e969f2&hm=d3f8d1b7d865bc2697c77bb804e653172670eac2bb41856b6b728ad954af08d2&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302779986546812/phaidei-v0-wrfnwfjzonhe1.png?ex=68eabb7a&is=68e969fa&hm=187ac5bff20f362c7243ef2b4aff1ca24c2ea57f78e94a0c0d9c16bef50f83a5&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302817957711903/relax-v0-o1ssh4gu831f1.png?ex=68eabb83&is=68e96a03&hm=06f36624608cce4e51cee03c8511679dd9a0d1fc80a815f98d3d8d8090fa09c9&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302843400228944/myphai-bath-battle-v0-5t62xwt044qe1.png?ex=68eabb89&is=68e96a09&hm=cc8e94456f530b46eb520b60720d88318ca2813a6b5095c8e5cd4fed471ff11d&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302878636703857/phaidei-v0-l8ax5o0ipacf1.png?ex=68eabb91&is=68e96a11&hm=83a46d112d4a7786bf0ff4dd50d0363ee5aa67c9ce26fed48327425def770cdc&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302951705804831/meowdei-and-pupnon-artist-v0-0v33vvf4y5ye1.png?ex=68eabba3&is=68e96a23&hm=21d5bb36270441c1506adce317040e13fa7bd021286726eb1867977108c2ca9b&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426302976355733697/accident-v0-g9pfjy905a7f1.png?ex=68eabba8&is=68e96a28&hm=27bbe661e044c7faaed57f6b51466c9c95b8f260e8513740b1a4bca3dcb080f3&",
    "https://cdn.discordapp.com/attachments/1333530116940365964/1426303035528712336/school-au-by-v0-zhnmfwl54xne1.png?ex=68eabbb7&is=68e96a37&hm=b087871b00b72719b6e859c9c0fe34e65b0f4cc6165a54e8846d96427067f58c&",

]

PHAIDEI_EMOJIS: list[str] = [
    "(˶˃ᆺ˂˶)",
    "(ฅ˶•ω•˶ฅ)",
    "(=｀ω´=)",
    "(=^･ω･^=)",
    "(=˶ↀωↀ˶=)",
    "(ᵕ´∇`ᵕ)",
]

PHAIDEI_MESSAGES: list[str] = [
    "(˶˃ᆺ˂˶)",
    "(ฅ˶•ω•˶ฅ)",
    "(=｀ω´=)",
    "(=^･ω･^=)",
    "(=˶ↀωↀ˶=)",
    "(ᵕ´∇`ᵕ)",
]


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("WISE_WORDS_DATA_DIR", "/mnt/data"))  # default to volume mount
USER_WISE_STORAGE_FILE = DATA_DIR / "user_wise_sayings.json"


# =====================
# GitHub Integration for Wise Sayings
# =====================
def _gh_headers():
    """Return headers for GitHub API requests."""
    return {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json"
    }


async def load_github_sayings() -> list[str]:
    """Load wise sayings from GitHub repository."""
    if not (GITHUB_TOKEN and GITHUB_REPO):
        logger.info("GitHub not configured; skipping remote wise sayings load.")
        return []
    
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    
    try:
        response = await asyncio.to_thread(requests.get, url, headers=_gh_headers(), timeout=10)
        
        if response.status_code == 404:
            logger.info("GitHub wise sayings file doesn't exist yet. Will be created on first save.")
            return []
        
        response.raise_for_status()
        
        data = response.json()
        content_b64 = data.get("content", "")
        if not content_b64:
            return []
        
        text = base64.b64decode(content_b64).decode("utf-8")
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        logger.info("Loaded %d wise sayings from GitHub.", len(lines))
        return lines
    
    except Exception as exc:
        logger.error("Failed to load wise sayings from GitHub: %s", exc)
        return []


async def push_github_sayings(lines: list[str], commit_message: str = "Update wise sayings") -> bool:
    """Push wise sayings to GitHub repository."""
    if not (GITHUB_TOKEN and GITHUB_REPO):
        logger.warning("GitHub not configured; cannot push wise sayings.")
        return False
    
    url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE_PATH}"
    
    try:
        # Get current file SHA if it exists
        get_response = await asyncio.to_thread(requests.get, url, headers=_gh_headers(), timeout=10)
        sha = None
        if get_response.status_code == 200:
            sha = get_response.json().get("sha")
        
        # Prepare content
        content_text = "\n".join(lines)
        content_b64 = base64.b64encode(content_text.encode("utf-8")).decode("utf-8")
        
        # Build payload
        payload = {
            "message": commit_message,
            "content": content_b64
        }
        if sha:
            payload["sha"] = sha
        
        # Push to GitHub
        put_response = await asyncio.to_thread(
            requests.put, 
            url, 
            headers=_gh_headers(), 
            json=payload, 
            timeout=10
        )
        put_response.raise_for_status()
        
        logger.info("Successfully pushed %d wise sayings to GitHub.", len(lines))
        return True
    
    except Exception as exc:
        logger.error("Failed to push wise sayings to GitHub: %s", exc)
        return False


def _chunk_user_wise_sayings(max_chars: int = MAX_WISE_SAYINGS_LIST_CHARS) -> list[str]:
    if not USER_WISE_SAYINGS:
        return []

    chunks: list[str] = []
    current_lines: list[str] = []
    current_length = 0

    for position, saying in enumerate(USER_WISE_SAYINGS, start=1):
        line = f"{position}. {saying}"
        # +1 for newline that will be added when joining
        projected_length = current_length + len(line) + (1 if current_lines else 0)
        if projected_length > max_chars and current_lines:
            chunks.append("\n".join(current_lines))
            current_lines = [line]
            current_length = len(line)
        else:
            current_lines.append(line)
            current_length = projected_length

    if current_lines:
        chunks.append("\n".join(current_lines))

    return chunks


class WiseWordsPaginator(discord.ui.View):
    def __init__(self, owner_id: int, chunks: list[str], header: str):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.chunks = chunks or ["_None yet._"]
        self.header = header
        self.current_index = 0
        self.message: Optional[discord.Message] = None
        self._update_button_states()

    def _page_text(self) -> str:
        total = len(self.chunks)
        body = self.chunks[self.current_index]
        page_indicator = f"Page {self.current_index + 1}/{total}" if total > 1 else ""
        parts = [self.header]
        if page_indicator:
            parts.append(page_indicator)
        parts.append(f"```md\n{body}\n```")
        return "\n".join(parts)

    def _update_button_states(self):
        total = len(self.chunks)
        prev_disabled = self.current_index == 0
        next_disabled = self.current_index >= total - 1
        self.prev_button.disabled = prev_disabled
        self.next_button.disabled = next_disabled

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message(
                "This paginator belongs to someone else.",
                ephemeral=True,
            )
            return False
        return True

    async def _refresh(self, interaction: discord.Interaction):
        self._update_button_states()
        await interaction.response.edit_message(content=self._page_text(), view=self)

    @discord.ui.button(emoji="⬅️", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, _: discord.ui.Button):
        if self.current_index > 0:
            self.current_index -= 1
        await self._refresh(interaction)

    @discord.ui.button(emoji="➡️", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, _: discord.ui.Button):
        if self.current_index < len(self.chunks) - 1:
            self.current_index += 1
        await self._refresh(interaction)

    async def on_timeout(self):
        self.prev_button.disabled = True
        self.next_button.disabled = True
        if self.message is not None:
            try:
                await self.message.edit(view=self)
            except (discord.Forbidden, discord.HTTPException):
                pass


def _load_user_wise_storage() -> tuple[list[str], dict[int, str]]:
    """Load user wise sayings from local storage (fallback only)."""
    if not USER_WISE_STORAGE_FILE.exists():
        return [], {}

    try:
        with USER_WISE_STORAGE_FILE.open("r", encoding="utf-8") as handle:
            raw_data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load wise sayings storage; starting fresh: %s", exc)
        return [], {}

    sayings = raw_data.get("sayings")
    if not isinstance(sayings, list):
        sayings = []

    message_lookup_raw = raw_data.get("message_lookup", {})
    lookup: dict[int, str] = {}
    if isinstance(message_lookup_raw, dict):
        for key, value in message_lookup_raw.items():
            if not isinstance(value, str):
                continue
            try:
                lookup[int(key)] = value
            except (TypeError, ValueError):
                continue

    sanitized_sayings = [str(item) for item in sayings if isinstance(item, str)]
    return sanitized_sayings, lookup


async def _persist_user_wise_storage_locked():
    """Persist user wise sayings to GitHub (primary) and local storage (backup)."""
    # Push to GitHub
    if GITHUB_TOKEN and GITHUB_REPO:
        success = await push_github_sayings(
            USER_WISE_SAYINGS,
            f"Update wise sayings ({len(USER_WISE_SAYINGS)} total)"
        )
        if not success:
            logger.warning("GitHub push failed; wise sayings only saved locally.")
    
    # Also save locally as backup
    snapshot = {
        "sayings": list(USER_WISE_SAYINGS),
        "message_lookup": {str(message_id): text for message_id, text in USER_WISE_MESSAGE_LOOKUP.items()},
    }

    def _write_snapshot(data: dict[str, object]):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with USER_WISE_STORAGE_FILE.open("w", encoding="utf-8") as handle:
                json.dump(data, handle, ensure_ascii=False, indent=2)
        except Exception as exc:
            logger.warning("Failed to write local wise sayings backup: %s", exc)

    await asyncio.to_thread(_write_snapshot, snapshot)


# Load wise sayings at module level (will be completed in bot startup)
_loaded_sayings, _loaded_lookup = _load_user_wise_storage()
if _loaded_sayings:
    USER_WISE_SAYINGS.extend(_loaded_sayings)
if _loaded_lookup:
    USER_WISE_MESSAGE_LOOKUP.update(_loaded_lookup)
if _loaded_sayings:
    logger.info("Loaded %d user-added wise sayings from local storage.", len(USER_WISE_SAYINGS))


@dataclass(frozen=True)
class CantinaConfig:
    key: str
    display_name: str
    close_time: time
    url_builder: Callable[[date], Sequence[str]]
    auto_post: bool = False


def build_gaudeamus_url(target_date: date) -> Sequence[str]:
    year = target_date.strftime("%Y")
    month = target_date.strftime("%m")
    dmy = target_date.strftime('%d.%m.%Y')
    legacy_filename = f"GAU-{target_date.strftime('%d-%b-%Y').upper()}.pdf"
    base_path = f"{BASE_PDF_URL}/{year}/{month}"
    return (
        f"{base_path}/Meniu-Gaudeamus-{dmy}-.pdf",  # naming used since late 2026
        f"{base_path}/Meniu-Gaudeamus-{dmy}.pdf",
        f"{base_path}/Meniu-site-GAU-{dmy}.pdf",
        f"{base_path}/{legacy_filename}",
    )


def build_titu_url(target_date: date) -> Sequence[str]:
    year = target_date.strftime("%Y")
    month = target_date.strftime("%m")
    month_abbr = target_date.strftime("%b").upper()
    legacy_filename = f"{target_date.day}-{month_abbr}-TM.pdf"
    base_path = f"{BASE_PDF_URL}/{year}/{month}"
    return (
        f"{base_path}/MENIU-{target_date.strftime('%d.%m')}.pdf",  # naming used since late 2026
        f"{base_path}/meniu.pdf",
        f"{base_path}/{legacy_filename}",
    )


def build_akademos_url(target_date: date) -> Sequence[str]:
    year = target_date.strftime("%Y")
    month = target_date.strftime("%m")
    dmy = target_date.strftime('%d.%m.%Y')
    legacy_filename = f"AK-{target_date.strftime('%d-%b-%Y').upper()}-.pdf"
    base_path = f"{BASE_PDF_URL}/{year}/{month}"
    return (
        f"{base_path}/Meniu-site-Akademos-{dmy}.pdf",  # naming used since late 2026
        f"{base_path}/MENIU-AKADEMOS-{dmy}.pdf",
        f"{base_path}/{legacy_filename}",
    )


# The university lists today's menu links on this page. Filenames keep changing,
# so the link found here is tried first and the guessed filenames above are the fallback.
MENU_PAGE_URL = "https://www.uaic.ro/meniul-zilei-la-cantinele-universitatii/"
MENU_PAGE_TTL = timedelta(minutes=10)
ROMANIAN_MONTHS = {
    "ianuarie": 1, "februarie": 2, "martie": 3, "aprilie": 4, "mai": 5, "iunie": 6,
    "iulie": 7, "august": 8, "septembrie": 9, "octombrie": 10, "noiembrie": 11, "decembrie": 12,
}
CANTINA_PAGE_KEYWORDS = {"gau": "gaudeamus", "titu": "titu", "aka": "akademos"}
_MENU_ENTRY_RE = re.compile(
    r"Meniul\s+Cantinei\s+(?P<name>[^<>]{1,60}?)\s+pentru\s+data\s+de\s+"
    r"(?P<day>\d{1,2})\s+(?P<month>[a-zA-Z]+)\s+(?P<year>\d{4})",
    re.IGNORECASE,
)
_PDF_LINK_TAG_RE = re.compile(r'<a\b[^>]*\bhref="(?P<url>[^"]+\.pdf)"[^>]*>', re.IGNORECASE)
_PDF_MARKER_RE = re.compile(r"\[\[PDF:(?P<url>[^\]]+)\]\]")
_menu_page_cache: Tuple[Optional[datetime], dict] = (None, {})


def parse_menu_page(page_html: str) -> dict:
    """Return {(cantina_key, date): pdf_url} for every menu listed on the page."""
    # Canteen names and dates are wrapped in <b>/<span> tags, so strip tags first,
    # keeping each PDF link as a [[PDF:url]] marker where it appeared.
    text = _PDF_LINK_TAG_RE.sub(lambda m: f" [[PDF:{m.group('url')}]] ", page_html)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    entries = list(_MENU_ENTRY_RE.finditer(text))
    found: dict = {}
    for index, match in enumerate(entries):
        month = ROMANIAN_MONTHS.get(match.group("month").lower())
        if month is None:
            continue
        try:
            menu_date = date(int(match.group("year")), month, int(match.group("day")))
        except ValueError:
            continue
        # The link must sit between this entry and the next one.
        end = entries[index + 1].start() if index + 1 < len(entries) else match.end() + 1500
        link = _PDF_MARKER_RE.search(text, match.end(), end)
        if link is None:
            continue
        name = match.group("name").lower()
        for key, keyword in CANTINA_PAGE_KEYWORDS.items():
            if keyword in name:
                found.setdefault((key, menu_date), link.group("url"))
    return found


async def get_listed_menu_url(cantina_key: str, target_date: date) -> Optional[str]:
    global _menu_page_cache
    fetched_at, listing = _menu_page_cache
    now = datetime.now(ROMANIA_TZ)
    if fetched_at is None or now - fetched_at > MENU_PAGE_TTL:
        try:
            response = await asyncio.to_thread(
                requests.get,
                MENU_PAGE_URL,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"},
                timeout=30,
                verify=False,
            )
            response.raise_for_status()
            listing = parse_menu_page(response.text)
            _menu_page_cache = (now, listing)
            print(f"🗒️ Menu page lists: {sorted((k, d.isoformat()) for k, d in listing)}")
        except Exception as exc:
            print(f"⚠️ Could not read the menu page: {exc}")
            return None
    return listing.get((cantina_key, target_date))


CANTINAS = {
    "gau": CantinaConfig(
        key="gau",
        display_name="Gaudeamus",
        close_time=DEFAULT_CLOSE_TIME,
        url_builder=build_gaudeamus_url,
        auto_post=True,
    ),
    "titu": CantinaConfig(
        key="titu",
        display_name="Titu Maiorescu",
        close_time=TITU_CLOSE_TIME,
        url_builder=build_titu_url,
    ),
    "aka": CantinaConfig(
        key="aka",
        display_name="Akademos",
        close_time=DEFAULT_CLOSE_TIME,
        url_builder=build_akademos_url,
    ),
}

DEFAULT_CANTINA_KEY = "gau"

# =====================
# BOT SETUP
# =====================
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

pdf_cache: dict[str, List[bytes]] = {}
cache_lock = asyncio.Lock()
wise_words_lock = asyncio.Lock()
last_channel_id = CHANNEL_ID


def make_cache_key(cantina_key: str, target_date: date) -> str:
    return f"{cantina_key}:{target_date:%Y-%m-%d}"


async def get_cached_images(cantina_key: str, target_date: date) -> Optional[List[bytes]]:
    key = make_cache_key(cantina_key, target_date)
    async with cache_lock:
        cached = pdf_cache.get(key)
    if cached is None:
        return None
    return list(cached)


async def store_cached_images(cantina_key: str, target_date: date, image_bytes_list: Sequence[bytes]):
    key = make_cache_key(cantina_key, target_date)
    async with cache_lock:
        pdf_cache[key] = list(image_bytes_list)


async def fetch_and_cache_pdf(
    cantina: CantinaConfig,
    target_date: date,
    retries: int = 3,
    delay: int = 5,
) -> Optional[Tuple[List[bytes], bool]]:
    cached = await get_cached_images(cantina.key, target_date)
    if cached is not None:
        return cached, True

    raw_candidates = cantina.url_builder(target_date)
    if isinstance(raw_candidates, str):
        raw_candidates = [raw_candidates]
    listed_url = await get_listed_menu_url(cantina.key, target_date)
    if listed_url:
        raw_candidates = [listed_url, *raw_candidates]
    # Preserve order while removing duplicates and filtering out empty values
    seen_urls = set()
    pdf_urls = []
    for candidate in raw_candidates:
        if not candidate or candidate in seen_urls:
            continue
        pdf_urls.append(candidate)
        seen_urls.add(candidate)

    if not pdf_urls:
        return None

    for attempt in range(1, retries + 1):
        for variant_index, pdf_url in enumerate(pdf_urls, start=1):
            try:
                print(f"📥 Attempt {attempt}.{variant_index} to fetch PDF from {pdf_url}...")
                
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                }
                response = await asyncio.to_thread(requests.get, pdf_url, headers=headers, timeout=60, verify=False)
                
                response.raise_for_status()

                pdf_document = fitz.open(stream=response.content, filetype="pdf")
                image_bytes_list: List[bytes] = []
                for page_num in range(len(pdf_document)):
                    page = pdf_document.load_page(page_num)
                    pix = page.get_pixmap()
                    image_bytes_list.append(pix.tobytes("png"))

                if not image_bytes_list:
                    print("❌ The PDF was empty or could not be read.")
                    return None

                await store_cached_images(cantina.key, target_date, image_bytes_list)
                print("✅ PDF fetched, converted, and cached.")
                return image_bytes_list, False
            except Exception as e:
                print(f"❌ Attempt {attempt}.{variant_index} failed: {e}")
        if attempt < retries:
            print(f"⏳ Waiting {delay}s before retrying...")
            await asyncio.sleep(delay)
    print("❌ All attempts failed. Could not fetch PDF.")
    return None

# ========== Menu Dispatch ==========
async def resolve_menu_images(
    cantina: CantinaConfig,
    candidate_dates: Sequence[date],
    retries: int = 3,
    delay: int = 5,
) -> Optional[Tuple[date, List[bytes], bool]]:
    seen: set[date] = set()
    for target_date in candidate_dates:
        if not isinstance(target_date, date):
            continue
        if target_date in seen:
            continue
        seen.add(target_date)
        if target_date.weekday() >= 5:
            continue
        result = await fetch_and_cache_pdf(cantina, target_date, retries=retries, delay=delay)
        if result is None:
            continue
        images, from_cache = result
        return target_date, images, from_cache
    return None


async def send_menu(
    cantina: CantinaConfig,
    channel,
    send_message_func,
    candidate_dates: Sequence[date],
    content_builder: Callable[[date, bool], str],
    failure_message: Optional[str] = None,
) -> Tuple[bool, Optional[date]]:
    global last_channel_id

    if not channel:
        print("❌ Channel not found. Check your channel settings.")
        return False, None

    if hasattr(channel, "guild") and channel.guild is not None:
        bot_member = channel.guild.me or channel.guild.get_member(bot.user.id)
        if bot_member is not None:
            perms = channel.permissions_for(bot_member)
            channel_label = getattr(channel, "name", None) or getattr(channel, "id", "unknown")
            print(
                f"ℹ️ Bot perms in #{channel_label}: "
                f"send_messages={perms.send_messages}, attach_files={perms.attach_files}, "
                f"embed_links={perms.embed_links}, send_msgs_in_threads={getattr(perms, 'send_messages_in_threads', True)}"
            )

    resolved = await resolve_menu_images(cantina, candidate_dates)
    if resolved is None:
        if failure_message:
            try:
                await send_message_func(failure_message)
            except discord.Forbidden:
                print("❌ Missing permission to send failure notice in the target channel.")
        return False, None

    actual_date, images, from_cache = resolved
    files = [
        discord.File(BytesIO(img_bytes), filename=f"{cantina.key}-menu-{actual_date:%Y-%m-%d}-page-{idx + 1}.png")
        for idx, img_bytes in enumerate(images)
    ]
    content = content_builder(actual_date, from_cache)

    try:
        await send_message_func(content, files=files)
        channel_id = getattr(channel, "id", None)
        if channel_id and cantina.auto_post:
            last_channel_id = channel_id
        return True, actual_date
    except discord.Forbidden:
        print("❌ Missing permission to post menu in the target channel.")
        return False, None

# ========== Scheduling ==========
def _to_romania(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ROMANIA_TZ)
    return dt.astimezone(ROMANIA_TZ)


def build_candidate_dates(today: date, include_today: bool, max_entries: int = 5) -> List[date]:
    dates: List[date] = []
    if include_today and today.weekday() < 5:
        dates.append(today)

    current = today - timedelta(days=1)
    attempts = 0
    total_needed = max_entries + (1 if include_today and today.weekday() < 5 else 0)

    while len(dates) < total_needed and attempts < 21:
        if current.weekday() < 5:
            dates.append(current)
        current -= timedelta(days=1)
        attempts += 1

    if not dates:
        fallback = today
        while fallback.weekday() >= 5:
            fallback -= timedelta(days=1)
        dates.append(fallback)

    return dates


def determine_command_scenario(cantina: CantinaConfig, now: datetime) -> Tuple[str, List[date]]:
    now = _to_romania(now)
    today = now.date()
    weekday = today.weekday()

    if weekday >= 5:
        return "weekend", build_candidate_dates(today, include_today=False)

    current_time = now.time()
    if current_time < OPEN_TIME:
        return "before_open", build_candidate_dates(today, include_today=False)
    if current_time > cantina.close_time:
        return "after_close", build_candidate_dates(today, include_today=True)
    return "open", build_candidate_dates(today, include_today=True)


def format_human_date(target_date: date) -> str:
    return target_date.strftime("%A, %d %B %Y")


def build_menu_message(
    cantina: CantinaConfig,
    scenario: str,
    actual_date: date,
    request_date: date,
    from_cache: bool,
) -> str:
    cache_note = " (from cache)" if from_cache else ""
    actual_str = format_human_date(actual_date)

    if scenario == "weekend":
        return (
            f"{cantina.display_name} is closed during weekends. "
            f"Here’s the most recent menu from {actual_str}{cache_note}:"
        )

    if scenario == "before_open":
        return (
            f"{cantina.display_name} hasn’t opened yet today. "
            f"Here’s the latest available menu from {actual_str}{cache_note}:"
        )

    if scenario == "after_close":
        if actual_date == request_date:
            return (
                f"{cantina.display_name} is closed for today, but here’s today’s menu{cache_note}:"
            )
        return (
            f"{cantina.display_name} is closed for today. "
            f"Here’s the most recent menu from {actual_str}{cache_note}:"
        )

    if scenario == "auto":
        if actual_date == request_date:
            return f"Here’s today’s {cantina.display_name} menu{cache_note}:"
        return (
            f"Here’s the most recent {cantina.display_name} menu from {actual_str}{cache_note}:"
        )

    # default "open"
    if actual_date == request_date:
        return f"Here’s today’s {cantina.display_name} menu{cache_note}:"
    return f"Here’s the most recent {cantina.display_name} menu from {actual_str}{cache_note}:"


async def send_gif_response(
    interaction: discord.Interaction,
    message: str,
    gif_url: str,
    *,
    defer_if_needed: bool = False,
):
    content = f"{message}\n[- Cantina-chan <3]({gif_url})"
    try:
        if defer_if_needed and not interaction.response.is_done():
            await interaction.response.defer()
        if interaction.response.is_done():
            await interaction.followup.send(content)
        else:
            await interaction.response.send_message(content)
    except (discord.HTTPException, discord.InteractionResponded) as exc:
        logger.warning("Failed to send GIF response, retrying as follow-up: %s", exc)
        if interaction.response.is_done():
            await interaction.followup.send(content)
        else:
            await interaction.response.send_message(content)

async def start_health_server():
    """Starts a small web server to keep the bot accessible."""
    async def handle_ping(request):
        return web.Response(text="CantinaBot is awake and serving menus!")

    app = web.Application()
    app.router.add_get('/', handle_ping)
    
    # Railway provides the PORT environment variable
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080)) 
    site = web.TCPSite(runner, '0.0.0.0', port)
    await site.start()
    print(f"🌍 Web server started on port {port}")


# ========== Auto-post Loop ==========
async def auto_post_loop():
    await bot.wait_until_ready()
    print("✅ Auto-post loop started.")

    while not bot.is_closed():
        try:
            now = datetime.now(ROMANIA_TZ)
            
            # 1. Check if it's a weekday (Mon-Fri)
            if now.weekday() >= 5:
                # Sleep until Monday (approx check every hour)
                await asyncio.sleep(3600)
                continue

            # 2. Check if we are in the active window (11:30 AM - 1:30 PM)
            start_time = now.replace(hour=11, minute=30, second=0, microsecond=0)
            end_time = now.replace(hour=13, minute=30, second=0, microsecond=0)

            if start_time <= now < end_time:
                channel = bot.get_channel(CHANNEL_ID)
                if not channel:
                    print("⚠️ Channel not found for auto-post.")
                    await asyncio.sleep(60)
                    continue

                # 3. Check history: Did we ALREADY post today?
                already_posted = False
                today_str = now.strftime("%Y-%m-%d")
                
                # Check last 20 messages for a file sent by us today
                async for message in channel.history(limit=20):
                    if message.author.id == bot.user.id and message.attachments:
                        # Check if the attachment looks like today's menu
                        if today_str in message.content or any(today_str in att.filename for att in message.attachments):
                            already_posted = True
                            break
                
                if not already_posted:
                    print(f"🔎 Checking for menu at {now.strftime('%H:%M')}...")
                    cantina = CANTINAS[DEFAULT_CANTINA_KEY]
                    # Try to fetch
                    target_date = now.date()
                    resolved = await resolve_menu_images(cantina, [target_date])
                    
                    if resolved:
                        actual_date, images, from_cache = resolved
                        # Only post if it's actually TODAY'S menu
                        if actual_date == target_date:
                            print("✅ Found today's menu! Posting...")
                            await send_menu(
                                cantina,
                                channel,
                                channel.send,
                                [target_date],
                                lambda d, c: f"Here’s today’s {cantina.display_name} menu:",
                            )
                        else:
                            print("⚠️ Menu found, but it's old. Waiting...")
                    else:
                        print("❌ Menu not uploaded yet.")
                else:
                    print("✅ Menu already posted for today.")

                # Wait 5 minutes before checking again
                await asyncio.sleep(300)

            else:
                # It's either too early or too late.
                # If too early, check every minute until 11:30
                if now < start_time:
                     await asyncio.sleep(60)
                else:
                     # Too late, wait a bit longer (1 hour)
                     await asyncio.sleep(3600)

        except Exception as e:
            print(f"❌ Error in auto loop: {e}")
            await asyncio.sleep(60)


async def handle_menu_interaction(interaction: discord.Interaction, cantina_key: str):
    cantina = CANTINAS[cantina_key]
    now = datetime.now(ROMANIA_TZ)
    scenario, candidate_dates = determine_command_scenario(cantina, now)

    success, posted_date = await send_menu(
        cantina,
        interaction.channel,
        interaction.followup.send,
        candidate_dates,
        lambda actual_date, from_cache: build_menu_message(
            cantina,
            scenario,
            actual_date,
            now.date(),
            from_cache,
        ),
        failure_message=(
            f"❌ Sorry, I couldn't fetch the {cantina.display_name} menu right now. Please try again later."
        ),
    )

# ========== Bot Events ==========
@bot.event
async def on_ready():
    print(f"✅ Logged in as {bot.user}")

    # Start the health server
    bot.loop.create_task(start_health_server())

    # Load wise sayings from GitHub on startup
    if GITHUB_TOKEN and GITHUB_REPO:
        logger.info("Loading wise sayings from GitHub...")
        github_sayings = await load_github_sayings()
        if github_sayings:
            async with wise_words_lock:
                # Merge GitHub sayings with local ones, avoiding duplicates
                for saying in github_sayings:
                    if saying not in USER_WISE_SAYINGS:
                        USER_WISE_SAYINGS.append(saying)
            logger.info("Total wise sayings after GitHub sync: %d", len(USER_WISE_SAYINGS))

    # Start the new loop
    if not hasattr(bot, "auto_post_task") or bot.auto_post_task is None or bot.auto_post_task.done():
        bot.auto_post_task = bot.loop.create_task(auto_post_loop())
        logger.info("Auto-post scheduler task started from on_ready.")
    else:
        logger.info("Auto-post scheduler already running.")

    try:
        synced = await bot.tree.sync()  # sync slash commands
        print(f"✅ Synced {len(synced)} slash commands.")
    except Exception as e:
        print(f"❌ Error syncing commands: {e}")


@bot.event
async def on_resumed():
    logger.info("Gateway session resumed.")


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return

    if payload.emoji.name not in {"❌", "x", "X"}:
        return

    if WISE_WORDS_ADMIN_USER_ID is None or payload.user_id != WISE_WORDS_ADMIN_USER_ID:
        return

    message_id = payload.message_id

    async with wise_words_lock:
        saying = USER_WISE_MESSAGE_LOOKUP.get(message_id)
        if not saying:
            return

        try:
            USER_WISE_SAYINGS.remove(saying)
        except ValueError:
            USER_WISE_MESSAGE_LOOKUP.pop(message_id, None)
            return

        USER_WISE_MESSAGE_LOOKUP.pop(message_id, None)
        await _persist_user_wise_storage_locked()

    channel = bot.get_channel(payload.channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(payload.channel_id)
        except Exception as exc:
            logger.warning("Failed to fetch channel for wise saying deletion: %s", exc)
            channel = None

    if channel is not None:
        try:
            message = await channel.fetch_message(message_id)
        except (discord.NotFound, discord.Forbidden):
            message = None

        if message is not None:
            try:
                await message.delete()
            except (discord.NotFound, discord.Forbidden) as exc:
                logger.warning("Failed to delete wise saying message after ❌ reaction: %s", exc)

        try:
            await channel.send(
                f"❌ Wise saying removed by <@{payload.user_id}>:\n> {saying}"
            )
        except discord.Forbidden as exc:
            logger.warning("Failed to send wise saying removal notice: %s", exc)

# ========== Prefix Commands ==========
@bot.command()
async def hello(ctx):
    await ctx.send(f"Hello {ctx.author.mention}! 👋")

@bot.command()
async def ping(ctx):
    await ctx.send("Pong!")

# ========== Slash Command ==========
@bot.tree.command(name="hello-world", description="A simple test command.")
async def hello_world(interaction: discord.Interaction):
    await interaction.response.send_message("Hello, world!")

@bot.tree.command(name="insult", description="why would you use this :<")
async def insult(interaction: discord.Interaction):
    message = random.choice(INSULT_RESPONSES)
    await send_gif_response(interaction, message, INSULT_GIF_URL)

@bot.tree.command(name="praise", description="Good job cantina-chan!")
async def praise(interaction: discord.Interaction):
    message = random.choice(PRAISE_RESPONSES)
    await send_gif_response(interaction, message, PRAISE_GIF_URL)


@bot.tree.command(name="wise-words", description="Share a bit of cantina wisdom")
async def wise_words(interaction: discord.Interaction):
    async with wise_words_lock:
        available_wisdom = WISE_SAYINGS + USER_WISE_SAYINGS

    if not available_wisdom:
        await interaction.response.send_message(
            "I don't have any wise sayings to share right now. Try adding one with /add-wise-words!",
            ephemeral=True,
        )
        return

    message = random.choice(available_wisdom)
    await send_gif_response(interaction, message, WISE_WORDS_GIF_URL)


@bot.tree.command(name="add-wise-words", description="Add a new wise saying to the bot")
@app_commands.describe(message="The wise saying to add")
async def add_wise_words(interaction: discord.Interaction, message: str):
    cleaned = message.strip()

    if not cleaned:
        await interaction.response.send_message(
            "Please provide a non-empty wise saying to add.",
            ephemeral=True,
        )
        return

    async with wise_words_lock:
        if cleaned in USER_WISE_SAYINGS:
            await interaction.response.send_message(
                "That wise saying is already in my collection!",
                ephemeral=True,
            )
            return
        position = len(USER_WISE_SAYINGS) + 1
        USER_WISE_SAYINGS.append(cleaned)

    public_message = (
        f"{interaction.user.mention} added a new wise saying (#{position}):\n"
        f"> {cleaned}"
    )

    await interaction.response.send_message(public_message)
    interaction_message = await interaction.original_response()

    async with wise_words_lock:
        USER_WISE_MESSAGE_LOOKUP[interaction_message.id] = cleaned
        await _persist_user_wise_storage_locked()


@bot.tree.command(name="delete-wise-words", description="List or remove user-added wise sayings")
@app_commands.describe(index="Index of the wise saying to delete (omit to list them)")
async def delete_wise_words(interaction: discord.Interaction, index: Optional[int] = None):
    if WISE_WORDS_ADMIN_USER_ID is None:
        await interaction.response.send_message(
            f"No wise words admin configured. Ask the bot owner to set {WISE_WORDS_ADMIN_ENV_VAR}.",
            ephemeral=True,
        )
        return

    if interaction.user.id != WISE_WORDS_ADMIN_USER_ID:
        await interaction.response.send_message(
            "You don't have permission to manage wise sayings.",
            ephemeral=True,
        )
        return

    async with wise_words_lock:
        if not USER_WISE_SAYINGS:
            await interaction.response.send_message(
                "There are no user-added wise sayings at the moment.",
                ephemeral=True,
            )
            return

        if index is None:
            chunks = _chunk_user_wise_sayings()
            header = (
                f"There are currently {len(USER_WISE_SAYINGS)} user-added wise sayings. "
                "Use the arrow buttons to browse and rerun /delete-wise-words with an index to remove one."
            )

            paginator = WiseWordsPaginator(interaction.user.id, chunks, header)
            await interaction.response.send_message(
                paginator._page_text(),
                view=paginator,
                ephemeral=True,
            )
            try:
                paginator.message = await interaction.original_response()
            except discord.HTTPException:
                paginator.message = None
            return

        if index < 1 or index > len(USER_WISE_SAYINGS):
            await interaction.response.send_message(
                f"Invalid index. Please choose a number between 1 and {len(USER_WISE_SAYINGS)}.",
                ephemeral=True,
            )
            return

        removed = USER_WISE_SAYINGS.pop(index - 1)
        message_ids_to_remove = [
            message_id
            for message_id, text in USER_WISE_MESSAGE_LOOKUP.items()
            if text == removed
        ]
        for message_id in message_ids_to_remove:
            USER_WISE_MESSAGE_LOOKUP.pop(message_id, None)

        await _persist_user_wise_storage_locked()

        await interaction.response.send_message(
            f"Removed wise saying: {removed}\n\n"
        )


@bot.tree.command(name="phaidei-say-gex", description="yay for yaoi!")
async def phaidei_say_gex(interaction: discord.Interaction):
    if not PHAIDEI_IMAGE_LINKS:
        await interaction.response.send_message(
            "No images are configured yet. Ask the bot owner to add some!",
            ephemeral=True,
        )
        return

    if not PHAIDEI_MESSAGES:
        await interaction.response.send_message(
            "No phrases are configured yet. Ask the bot owner to add some!",
            ephemeral=True,
        )
        return

    image_url = random.choice(PHAIDEI_IMAGE_LINKS)
    emoji = random.choice(PHAIDEI_EMOJIS) if PHAIDEI_EMOJIS else "(˶˃ᆺ˂˶)"
    formatted_image = f"[{emoji}]({image_url})"
    line = random.choice(PHAIDEI_MESSAGES)

    await interaction.response.send_message(f"{line}\n{formatted_image}")

@bot.tree.command(name="meniu", description="Post today’s Gaudeamus menu")
async def meniu(interaction: discord.Interaction):
    await interaction.response.defer()
    await handle_menu_interaction(interaction, "gau")


@bot.tree.command(name="meniu-gau", description="Post today’s Gaudeamus menu")
async def meniu_gau(interaction: discord.Interaction):
    await interaction.response.defer()
    await handle_menu_interaction(interaction, "gau")


@bot.tree.command(name="meniu-titu", description="Post today’s Titu Maiorescu menu")
async def meniu_titu(interaction: discord.Interaction):
    await interaction.response.defer()
    await handle_menu_interaction(interaction, "titu")


@bot.tree.command(name="meniu-aka", description="Post today’s Akademos menu")
async def meniu_aka(interaction: discord.Interaction):
    await interaction.response.defer()
    await handle_menu_interaction(interaction, "aka")

# ========== Would you rather ==========
import wyr  # noqa: E402

WYR_CHANNEL_ID = int(os.environ.get("WYR_CHANNEL_ID", "1434896715642568824"))
wyr.setup(bot, DATA_DIR, ROMANIA_TZ, WYR_CHANNEL_ID)

# Run the bot
bot.run(TOKEN)
