# CheatCore Discord Bot
# Requirements: Python 3.10+, discord.py 2.x  (pip install -r requirements.txt)

import json
import os
import socket
import time
import asyncio
import urllib.request
from pathlib import Path

# DNS fallback: some local DNS servers fail to resolve gateway.discord.gg.
_orig_getaddrinfo = socket.getaddrinfo

def _doh_resolve(host, port):
    req = urllib.request.Request(
        f"https://cloudflare-dns.com/dns-query?name={host}&type=A",
        headers={"accept": "application/dns-json"},
    )
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
    ips = [a["data"] for a in data.get("Answer", []) if a.get("type") == 1]
    out = []
    for ip in ips:
        out.extend(_orig_getaddrinfo(ip, port, socket.AF_INET, socket.SOCK_STREAM))
    return out

def _patched_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    try:
        return _orig_getaddrinfo(host, port, family, type, proto, flags)
    except socket.gaierror:
        if isinstance(host, str) and (host.endswith("discord.gg") or host.endswith("discord.com")):
            try:
                res = _doh_resolve(host, port or 443)
                if res:
                    return res
            except Exception:
                pass
        raise

socket.getaddrinfo = _patched_getaddrinfo

import discord
from discord import app_commands
from discord.ext import commands, tasks

BASE = Path(__file__).resolve().parent
CFG_PATH = BASE / "config.json"
DATA_PATH = BASE / "data.json"
ASSETS = BASE / "assets"

PINK = 0xFF69B4
DARK = 0x2B1B2F
GOLD = 0xFFD76A

# names: English (small caps) + emoji + Arabic
CATS = {
    "info": ("📢・ɪɴꜰᴏʀᴍᴀᴛɪᴏɴ", ["📢 INFORMATION"]),
    "comm": ("💬・ᴄᴏᴍᴍᴜɴɪᴛʏ", ["💬 COMMUNITY"]),
    "mc": ("🎮・ᴍɪɴᴇᴄʀᴀꜰᴛ", ["🎮 MINECRAFT"]),
    "support": ("🎫・ꜱᴜᴘᴘᴏʀᴛ", ["🎫 SUPPORT"]),
    "staff": ("🔒・ꜱᴛᴀꜰꜰ", ["🔒 STAFF"]),
    "voice": ("🔊・ᴠᴏɪᴄᴇ", ["🔊 VOICE"]),
}
CH = {
    "welcome": ("👋・ᴡᴇʟᴄᴏᴍᴇ・ترحيب", ["الترحيب"]),
    "announcements": ("📢・ᴀɴɴᴏᴜɴᴄᴇᴍᴇɴᴛꜱ・اعلانات", ["الاعلانات"]),
    "rules": ("📜・ʀᴜʟᴇꜱ・قوانين", ["القوانين"]),
    "ranks": ("💎・ʀᴀɴᴋꜱ・رانكات", ["الرانكات"]),
    "chat": ("💬・ɢᴇɴᴇʀᴀʟ-ᴄʜᴀᴛ・شات", ["الشات"]),
    "mcchat": ("⛏・ᴍɪɴᴇᴄʀᴀꜰᴛ-ᴄʜᴀᴛ・شات-ماينكرافت", ["شات-ماينكرافت"]),
    "media": ("🎬・ᴍᴇᴅɪᴀ・مقاطع", ["المقاطع"]),
    "suggestions": ("💡・ꜱᴜɢɢᴇꜱᴛɪᴏɴꜱ・اقتراحات", ["الاقتراحات"]),
    "serverinfo": ("🌐・ꜱᴇʀᴠᴇʀ-ɪɴꜰᴏ・معلومات-السيرفر", ["معلومات-السيرفر"]),
    "apply": ("📝・ᴀᴅᴍɪɴ-ᴀᴘᴘʟʏ・تقديم-اداري", ["تقديم-اداري"]),
    "reports": ("🚨・ʀᴇᴘᴏʀᴛꜱ・تقارير", ["التقارير"]),
    "staffchat": ("🛡・ꜱᴛᴀꜰꜰ-ᴄʜᴀᴛ・شات-الادارة", ["شات-الادارة"]),
    "logs": ("📋・ʙᴏᴛ-ʟᴏɢꜱ", ["bot-logs"]),
}
VOICE = {
    "vc_general": ("🔊・ɢᴇɴᴇʀᴀʟ", ["General"]),
    "vc_mc": ("🎮・ᴍɪɴᴇᴄʀᴀꜰᴛ-ᴠᴄ", ["Minecraft VC"]),
    "vc_staff": ("🛡・ꜱᴛᴀꜰꜰ-ᴠᴄ", ["Staff VC"]),
}

CFG = json.loads(CFG_PATH.read_text(encoding="utf-8"))
if not DATA_PATH.exists():
    DATA_PATH.write_text(json.dumps({"points": {}, "time": {}, "rank": {}, "linked": {}, "apps": [], "channels": {}}, indent=2), encoding="utf-8")
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
DATA.setdefault("channels", {})


def save_data():
    DATA_PATH.write_text(json.dumps(DATA, indent=2, ensure_ascii=False), encoding="utf-8")


intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.presences = True
bot = commands.Bot(command_prefix="!", intents=intents)


def asset_file(name: str):
    p = ASSETS / name
    if p.exists():
        return p
    stem = Path(name).stem
    for ext in (".png", ".jpg", ".jpeg"):
        q = ASSETS / (stem + ext)
        if q.exists():
            return q
    return None


def embed(title: str, description: str = "", color: int = PINK) -> discord.Embed:
    e = discord.Embed(title=title, description=description, color=color)
    e.set_footer(text="CHEATCORE ✿ PVP NETWORK")
    return e


# ------------------------------------------------------------------ points
def get_points(uid: int) -> int:
    return int(DATA["points"].get(str(uid), 0))


def set_points(uid: int, value: int):
    DATA["points"][str(uid)] = max(0, int(value))


def add_points(uid: int, value: int):
    set_points(uid, get_points(uid) + value)


def get_rank(uid: int) -> str:
    return DATA["rank"].get(str(uid), "none")


def progress_text(uid: int) -> str:
    need = int(CFG.get("discord_seconds", 6 * 3600))
    cur = min(need, int(DATA["time"].get(str(uid), 0)))
    left = max(0, need - cur)
    bars = 20
    filled = int(cur * bars / need)
    bar = "▰" * filled + "▱" * (bars - filled)
    h, m = left // 3600, (left % 3600) // 60
    return f"{bar}  `{h}h {m:02d}m` left"


def find_channel(guild, key):
    cid = DATA.get("channels", {}).get(key)
    if cid:
        c = guild.get_channel(int(cid))
        if c:
            return c
    name, aliases = CH[key]
    c = discord.utils.find(lambda x: x.name == name, guild.channels)
    if c:
        return c
    for a in aliases:
        c = discord.utils.find(lambda x: x.name == a, guild.channels)
        if c:
            return c
    return None


@tasks.loop(seconds=60)
async def presence_tick():
    """Every 60 seconds: members who are online in Discord earn points over time."""
    await bot.wait_until_ready()
    for guild in bot.guilds:
        for member in guild.members:
            if member.bot or member.status == discord.Status.offline:
                continue
            key = str(member.id)
            cur = int(DATA["time"].get(key, 0)) + 60
            need = int(CFG.get("discord_seconds", 6 * 3600))
            if cur >= need:
                cur = 0
                reward = int(CFG.get("discord_reward", 100))
                add_points(member.id, reward)
                try:
                    await member.send(embed=embed(
                        "✿ You earned points! | حصلت على نقاط!",
                        f"You stayed **6 hours** in **{guild.name}** and earned **+{reward} Points**.\n"
                        f"بقيت **6 ساعات** في **{guild.name}** وحصلت على **+{reward} نقطة**.\n\n"
                        f"Use `/points` and `/shop`.\nاستخدم `/points` و `/shop`.",
                    ))
                except Exception:
                    pass
            DATA["time"][key] = cur
    save_data()


# ------------------------------------------------------------------ shop view
class ShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _buy(self, interaction: discord.Interaction, rank: str):
        await interaction.response.defer(ephemeral=True)
        uid = interaction.user.id
        cur = get_rank(uid)
        if rank == "vip":
            price = int(CFG.get("vip_price", 5000))
            if cur in ("vip", "premium"):
                return await interaction.followup.send("You already have this rank or a better one.\nلديك هذا الرانك أو أفضل.", ephemeral=True)
            if get_points(uid) < price:
                return await interaction.followup.send(f"You need **{price - get_points(uid)}** more points for **VIP**.\nتحتاج **{price - get_points(uid)}** نقطة إضافية لشراء **VIP**.", ephemeral=True)
            set_points(uid, get_points(uid) - price)
            DATA["rank"][str(uid)] = "vip"
            role = discord.utils.get(interaction.guild.roles, name=CFG.get("vip_role", "VIP"))
            if role:
                await interaction.user.add_roles(role, reason="Bought VIP with points")
            save_data()
            return await interaction.followup.send("✿ You bought **VIP**! ✿\nتم شراء رانك **VIP** بنجاح!", ephemeral=True)
        else:
            price = int(CFG.get("premium_price", 100000))
            if cur == "premium":
                return await interaction.followup.send("You already have this rank.\nلديك هذا الرانك بالفعل.", ephemeral=True)
            if get_points(uid) < price:
                return await interaction.followup.send(f"You need **{price - get_points(uid)}** more points for **PREMIUM**.\nتحتاج **{price - get_points(uid)}** نقطة إضافية لشراء **PREMIUM**.", ephemeral=True)
            set_points(uid, get_points(uid) - price)
            DATA["rank"][str(uid)] = "premium"
            role = discord.utils.get(interaction.guild.roles, name=CFG.get("premium_role", "PREMIUM"))
            if role:
                await interaction.user.add_roles(role, reason="Bought PREMIUM with points")
            save_data()
            return await interaction.followup.send("✿ You bought **PREMIUM**! ✿\nتم شراء رانك **PREMIUM** بنجاح!", ephemeral=True)

    @discord.ui.button(label="Buy VIP • 5000", style=discord.ButtonStyle.success, emoji="💎", custom_id="buy_vip")
    async def vip(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._buy(interaction, "vip")

    @discord.ui.button(label="Buy PREMIUM • 100000", style=discord.ButtonStyle.danger, emoji="👑", custom_id="buy_premium")
    async def premium(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._buy(interaction, "premium")


# ------------------------------------------------------------------ admin application modal
class ApplyModal(discord.ui.Modal, title="Admin Application | تقديم إداري"):
    age = discord.ui.TextInput(label="Age | العمر", max_length=3, required=True)
    name = discord.ui.TextInput(label="Minecraft Username | اسمك في ماينكرافت", max_length=32, required=True)
    hours = discord.ui.TextInput(label="Hours played | ساعات لعبك", max_length=40, required=True)
    why = discord.ui.TextInput(label="Why should we pick you? | لماذا نختارك؟", style=discord.TextStyle.paragraph, max_length=600, required=True)
    exp = discord.ui.TextInput(label="Experience | خبرتك في الإدارة", style=discord.TextStyle.paragraph, max_length=400, required=False)

    async def on_submit(self, interaction: discord.Interaction):
        DATA["apps"].append({
            "user": interaction.user.id,
            "username": str(interaction.user),
            "age": str(self.age),
            "mc": str(self.name),
            "hours": str(self.hours),
            "why": str(self.why),
            "exp": str(self.exp),
            "time": int(time.time()),
            "status": "pending",
        })
        save_data()
        ch = find_channel(interaction.guild, "apply")
        if ch:
            e = embed("✿ New Admin Application | طلب إداري جديد", color=GOLD)
            e.add_field(name="Applicant | المتقدم", value=interaction.user.mention, inline=True)
            e.add_field(name="Age | العمر", value=str(self.age), inline=True)
            e.add_field(name="Minecraft", value=str(self.name), inline=True)
            e.add_field(name="Hours | الساعات", value=str(self.hours), inline=True)
            e.add_field(name="Experience | الخبرة", value=str(self.exp) or "—", inline=False)
            e.add_field(name="Why you? | لماذا نختارك؟", value=str(self.why), inline=False)
            await ch.send(embed=e)
        await interaction.response.send_message("✿ Your admin application was sent! | تم إرسال طلبك للإدارة!", ephemeral=True)


class ApplyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Submit Application | قدّم طلب", style=discord.ButtonStyle.primary, emoji="📝", custom_id="apply_admin")
    async def apply(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ApplyModal())


# ------------------------------------------------------------------ events
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} ({bot.user.id})", flush=True)
    # Sync slash commands to every guild instantly (global sync can take up to 1 hour)
    try:
        bot.tree.copy_global_to(guild=discord.Object(id=int(CFG.get("guild_id", 0) or 0))) if CFG.get("guild_id") else None
    except Exception as e:
        print("copy_global error:", e)
    for g in bot.guilds:
        try:
            bot.tree.copy_global_to(guild=g)
            await bot.tree.sync(guild=g)
            print("synced commands for", g.name, flush=True)
        except Exception as e:
            print("guild sync error:", g.name, e)
    try:
        await bot.tree.sync()
    except Exception as e:
        print("global sync error:", e)
    if not presence_tick.is_running():
        presence_tick.start()
    if CFG.get("auto_setup") and not DATA.get("setup_done"):
        gid = int(CFG.get("guild_id", 0) or 0)
        guild = bot.get_guild(gid) if gid else (bot.guilds[0] if bot.guilds else None)
        if guild:
            try:
                await build_server(guild)
                DATA["setup_done"] = True
                save_data()
                print("auto setup done for", guild.name, flush=True)
            except Exception as e:
                print("auto setup error:", e, flush=True)


@bot.event
async def on_member_join(member: discord.Member):
    ch = find_channel(member.guild, "welcome")
    if not ch:
        return
    rules = find_channel(member.guild, "rules")
    e = discord.Embed(
        title=f"✿ Welcome to {member.guild.name} ✿",
        description=(
            f"Hello {member.mention}, we are happy to see you here!\n"
            f"أهلاً بك {member.mention}، سعداء بانضمامك إلينا!\n\n"
            f"**✦ Member #{member.guild.member_count}**\n"
            f"Read the rules in {rules.mention if rules else 'the rules channel'} | اقرأ القوانين\n"
            f"Use `/link` to link your Minecraft account and `/points` to see your points.\n"
            f"استخدم `/link` لربط حسابك في ماينكرافت و `/points` لمعرفة نقاطك."
        ),
        color=PINK,
    )
    e.set_thumbnail(url=member.display_avatar.url)
    f = asset_file("banner") if False else asset_file("banner.png")
    if f:
        e.set_image(url=f"attachment://{f.name}")
        await ch.send(content=member.mention, embed=e, file=discord.File(f))
    else:
        await ch.send(content=member.mention, embed=e)
    role = discord.utils.get(member.guild.roles, name=CFG.get("member_role", "Member"))
    if role:
        try:
            await member.add_roles(role, reason="Auto role on join")
        except Exception:
            pass


@bot.event
async def on_member_remove(member: discord.Member):
    ch = find_channel(member.guild, "logs")
    if ch:
        await ch.send(embed=embed("Member left | غادر عضو", f"**{member}** left the server.\nغادر السيرفر.", DARK))


# ------------------------------------------------------------------ slash commands
@bot.tree.command(name="points", description="Show your points | اعرض نقاطك")
async def points_cmd(interaction: discord.Interaction):
    uid = interaction.user.id
    rank = get_rank(uid)
    rank_txt = {"none": "None | لا يوجد", "vip": "VIP 💎", "premium": "PREMIUM 👑"}.get(rank, rank)
    e = embed("✿ Your Points | نقاطك", color=PINK)
    e.set_thumbnail(url=interaction.user.display_avatar.url)
    e.add_field(name="Points | النقاط", value=f"**{get_points(uid)}**", inline=True)
    e.add_field(name="Rank | الرانك", value=rank_txt, inline=True)
    e.add_field(name="Next +100 points | النقاط القادمة", value=progress_text(uid), inline=False)
    e.add_field(
        name="How to earn | كيف تكسب",
        value="Stay **6 hours** in Discord → **+100 Points**\nابقَ **6 ساعات** في الديسكورد → **+100 نقطة**\n"
              "Play **5 hours** in Minecraft → **+100 Points**\nالعب **5 ساعات** في ماينكرافت → **+100 نقطة**",
        inline=False,
    )
    await interaction.response.send_message(embed=e, ephemeral=True)


@bot.tree.command(name="shop", description="Buy VIP or PREMIUM with points | اشترِ رانك بالنقاط")
async def shop_cmd(interaction: discord.Interaction):
    await interaction.response.defer()
    e = embed("✿ CheatCore Shop | المتجر", color=PINK)
    e.description = (
        f"**💎 VIP — {CFG.get('vip_price', 5000)} points | نقطة**\n"
        f"Pink name, VIP chat prefix, special perks.\n"
        f"اسم وردي، بريفكس VIP، ومزايا خاصة.\n\n"
        f"**👑 PREMIUM — {CFG.get('premium_price', 100000)} points | نقطة**\n"
        f"Best rank on the server, everything VIP has plus more.\n"
        f"أفضل رانك في السيرفر، كل مزايا VIP وأكثر.\n\n"
        f"Your points | نقاطك: **{get_points(interaction.user.id)}**"
    )
    f = asset_file("server_icon.png")
    if f:
        e.set_thumbnail(url=f"attachment://{f.name}")
        try:
            await interaction.followup.send(embed=e, view=ShopView(), file=discord.File(f))
        except Exception:
            await interaction.followup.send(embed=e, view=ShopView())
    else:
        await interaction.followup.send(embed=e, view=ShopView())


@bot.tree.command(name="apply", description="Apply to become an admin | قدّم طلب إداري")
async def apply_cmd(interaction: discord.Interaction):
    e = embed("✿ Admin Applications | التقديم الإداري", color=GOLD)
    e.description = (
        "Want to join our staff team?\n"
        "Press the button below and fill the application form.\n\n"
        "تبي تنضم لفريق الإدارة؟\n"
        "اضغط الزر تحت وعبّي نموذج التقديم."
    )
    await interaction.response.send_message(embed=e, view=ApplyView(), ephemeral=True)


@bot.tree.command(name="link", description="Link your Minecraft account | اربط حساب ماينكرافت")
@app_commands.describe(minecraft="Minecraft username | اسمك في ماينكرافت")
async def link_cmd(interaction: discord.Interaction, minecraft: str):
    DATA["linked"][str(interaction.user.id)] = minecraft
    save_data()
    await interaction.response.send_message(
        f"✿ Linked to Minecraft user **{minecraft}**.\nتم ربط حسابك باسم **{minecraft}**.",
        ephemeral=True,
    )


@bot.tree.command(name="top", description="Top 10 members by points | أفضل 10 أعضاء")
async def top_cmd(interaction: discord.Interaction):
    await interaction.response.defer()
    items = sorted(DATA["points"].items(), key=lambda kv: int(kv[1]), reverse=True)[:10]
    lines = []
    for i, (uid, pts) in enumerate(items, 1):
        try:
            u = await bot.fetch_user(int(uid))
            name = u.display_name
        except Exception:
            name = f"User {uid}"
        lines.append(f"**{i}.** {name} — `{pts}` points")
    e = embed("✿ Points Leaderboard | ترتيب النقاط", "\n".join(lines) if lines else "No data yet | لا توجد بيانات بعد", PINK)
    await interaction.followup.send(embed=e)


# ------------------------------------------------------------------ setup helpers
def norm(name: str) -> str:
    return name.strip().lower().replace(" ", "-")


async def ensure_role(guild, name, color, hoist=False):
    r = discord.utils.find(lambda x: x.name.lower() == name.lower(), guild.roles)
    if r:
        try:
            await r.edit(color=discord.Color(color), hoist=hoist, reason="CheatCore setup")
        except Exception:
            pass
        return r
    return await guild.create_role(name=name, color=discord.Color(color), hoist=hoist, reason="CheatCore setup")


async def ensure_category(guild, names, pos):
    name, aliases = names
    c = discord.utils.find(lambda x: x.name == name or x.name.lower() == name.lower(), guild.categories)
    if not c:
        c = discord.utils.find(lambda x: x.name in aliases, guild.categories)
        if c:
            try:
                await c.edit(name=name, position=pos, reason="CheatCore rename")
            except Exception:
                pass
    if not c:
        c = await guild.create_category(name=name, position=pos, reason="CheatCore setup")
    return c


async def ensure_text(guild, category, key, topic=None):
    name, aliases = CH[key]
    c = discord.utils.find(lambda x: x.name == name or x.name.lower() == name.lower(), guild.text_channels)
    if not c:
        c = discord.utils.find(lambda x: x.name in aliases, guild.text_channels)
    if c:
        try:
            await c.edit(name=name, category=category, topic=topic, reason="CheatCore setup")
        except Exception:
            pass
        return c
    return await guild.create_text_channel(name=name, category=category, topic=topic, reason="CheatCore setup")


async def ensure_voice(guild, category, key):
    name, aliases = VOICE[key]
    c = discord.utils.find(lambda x: x.name == name or x.name.lower() == name.lower(), guild.voice_channels)
    if not c:
        c = discord.utils.find(lambda x: x.name in aliases, guild.voice_channels)
    if c:
        try:
            await c.edit(name=name, category=category, reason="CheatCore setup")
        except Exception:
            pass
        return c
    return await guild.create_voice_channel(name=name, category=category, reason="CheatCore setup")


async def apply_bot_profile(g):
    # 1) Avatar (global bot avatar)
    av = asset_file("server_icon.png")
    if av:
        try:
            import base64
            mime = "image/jpeg" if av.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            body = json.dumps({"avatar": f"data:{mime};base64," + base64.b64encode(av.read_bytes()).decode("utf-8")}).encode("utf-8")
            req = urllib.request.Request(
                "https://discord.com/api/v10/users/@me", data=body, method="PATCH",
                headers={"Authorization": "Bot " + CFG["token"], "Content-Type": "application/json",
                         "User-Agent": "DiscordBot (https://cheatcore.local, 1.0)"},
            )
            with urllib.request.urlopen(req, timeout=20) as r:
                print("bot avatar updated:", r.status, flush=True)
        except Exception as e:
            print("avatar error:", e, flush=True)
    # 2) Bio (About Me) via REST
    try:
        bio = (
            "🎀 ᴄʜᴇᴀᴛᴄᴏʀᴇ ʙᴏᴛ ✦ شيتكور\n"
            "💎 نقاط و رانكات | Points & Ranks\n"
            "⛏ شات ماينكرافت | Minecraft Chat Bridge\n"
            "🎫 تقديمات و دعم | Apply & Support"
        )
        body = json.dumps({"bio": bio}).encode("utf-8")
        req = urllib.request.Request(
            "https://discord.com/api/v10/users/@me", data=body, method="PATCH",
            headers={"Authorization": "Bot " + CFG["token"], "Content-Type": "application/json",
                     "User-Agent": "DiscordBot (https://cheatcore.local, 1.0)"},
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            print("bot bio updated:", r.status, flush=True)
    except Exception as e:
        print("bio error:", e, flush=True)
    # 3) Bot role: decorated name + pretty pink color + hoisted to top
    try:
        role = None
        for r in g.roles:
            rn = r.name.lower()
            if not r.managed and ("ᴄʜᴇᴀᴛᴄᴏʀᴇ" in rn or "cheatcore" in rn or "شيتكور" in r.name) and r.id != g.id:
                role = r
                break
        if role is None:
            role = await ensure_role(g, "🤖・ᴄʜᴇᴀᴛᴄᴏʀᴇ・شيتكور", 0xFF2D6F, hoist=True)
        if role is not None:
            kwargs = {"name": "🤖・ᴄʜᴇᴀᴛᴄᴏʀᴇ・شيتكور", "colour": discord.Colour(0xFF2D6F), "hoist": True, "mentionable": False, "reason": "CheatCore setup"}
            try:
                await role.edit(colors=discord.Colour(0xFF2D6F), **kwargs)
            except TypeError:
                await role.edit(**kwargs)
            except Exception:
                await role.edit(**kwargs)
            try:
                await g.me.add_roles(role, reason="CheatCore setup")
            except Exception as e:
                print("bot role assign error:", e, flush=True)
    except Exception as e:
        print("bot role error:", e, flush=True)
    # 4) Guild nickname
    try:
        await g.me.edit(nick="ᴄʜᴇᴀᴛᴄᴏʀᴇ ✦", reason="CheatCore setup")
    except Exception as e:
        print("nick error:", e, flush=True)


async def build_server(g):
    # Bot profile: avatar, bio, nickname, role
    try:
        await apply_bot_profile(g)
    except Exception as e:
        print("bot profile error:", e, flush=True)

    # Server icon and banner
    try:
        icon_f = asset_file("server_icon.png")
        if icon_f:
            await g.edit(icon=icon_f.read_bytes())
        ban_f = asset_file("banner.png")
        if ban_f:
            await g.edit(banner=ban_f.read_bytes())
    except Exception as e:
        print("icon/banner error:", e, flush=True)

    # Roles
    roles = {}
    roles["owner"] = discord.utils.find(lambda r: r.name.lower().startswith("owner"), g.roles) or await ensure_role(g, "Owner | المالك", 0xFF2D6F, hoist=True)
    roles["admin"] = await ensure_role(g, "Admin", 0xFF69B4, hoist=True)
    roles["staff"] = await ensure_role(g, "Staff", 0xFFB6D9, hoist=True)
    roles["premium"] = await ensure_role(g, CFG.get("premium_role", "PREMIUM"), 0xFFD76A, hoist=True)
    roles["vip"] = await ensure_role(g, CFG.get("vip_role", "VIP"), 0xFF69B4, hoist=True)
    roles["member"] = await ensure_role(g, CFG.get("member_role", "Member"), 0xB9A7C9)
    roles["bots"] = await ensure_role(g, CFG.get("bot_role", "Bots"), 0x555555)
    try:
        await g.me.add_roles(roles["bots"], reason="CheatCore setup")
    except Exception:
        pass

    # Categories
    cat_info = await ensure_category(g, CATS["info"], 0)
    cat_comm = await ensure_category(g, CATS["comm"], 1)
    cat_mc = await ensure_category(g, CATS["mc"], 2)
    cat_supp = await ensure_category(g, CATS["support"], 3)
    cat_staff = await ensure_category(g, CATS["staff"], 4)
    cat_voice = await ensure_category(g, CATS["voice"], 5)

    # Channels
    ch_welcome = await ensure_text(g, cat_info, "welcome", "Welcome new members | ترحيب بالأعضاء")
    ch_ann = await ensure_text(g, cat_info, "announcements", "Announcements | اعلانات")
    ch_rules = await ensure_text(g, cat_info, "rules", "Server rules | قوانين السيرفر")
    ch_ranks = await ensure_text(g, cat_info, "ranks", "Ranks and points | الرانكات والنقاط")
    ch_chat = await ensure_text(g, cat_comm, "chat", "General chat | الشات العام")
    ch_mcchat = await ensure_text(g, cat_comm, "mcchat", "Minecraft chat bridge | شات ماينكرافت")
    ch_media = await ensure_text(g, cat_comm, "media", "Clips and media | مقاطع")
    ch_sugg = await ensure_text(g, cat_comm, "suggestions", "Suggestions | اقتراحات")
    ch_server = await ensure_text(g, cat_mc, "serverinfo", "Server info | معلومات السيرفر")
    ch_apply = await ensure_text(g, cat_supp, "apply", "Admin applications | تقديم إداري")
    ch_reports = await ensure_text(g, cat_supp, "reports", "Reports | تقارير")
    ch_staff = await ensure_text(g, cat_staff, "staffchat", "Staff chat | شات الإدارة")
    ch_logs = await ensure_text(g, cat_staff, "logs", "Bot logs | سجل البوت")
    await ensure_voice(g, cat_voice, "vc_general")
    await ensure_voice(g, cat_voice, "vc_mc")
    await ensure_voice(g, cat_voice, "vc_staff")

    DATA["channels"] = {
        "welcome": ch_welcome.id, "announcements": ch_ann.id, "rules": ch_rules.id, "ranks": ch_ranks.id,
        "chat": ch_chat.id, "mcchat": ch_mcchat.id, "media": ch_media.id, "suggestions": ch_sugg.id,
        "serverinfo": ch_server.id, "apply": ch_apply.id, "reports": ch_reports.id,
        "staffchat": ch_staff.id, "logs": ch_logs.id,
    }
    save_data()

    # Staff-only permissions
    for c in (ch_staff, ch_logs):
        try:
            await c.set_permissions(g.default_role, view_channel=False)
            await c.set_permissions(roles["owner"], view_channel=True, send_messages=True)
            await c.set_permissions(roles["admin"], view_channel=True, send_messages=True)
            await c.set_permissions(roles["staff"], view_channel=True, send_messages=True)
        except Exception:
            pass
    # hide admin apply channel from everyone except staff and owner? keep visible so members can apply via /apply
    # Welcome embed
    try:
        await ch_welcome.purge(limit=5)
    except Exception:
        pass
    e = embed("✿ Welcome to CHEATCORE ✿", color=PINK)
    e.description = (
        "**CHEATCORE PVP NETWORK**\n\n"
        "Hello and welcome to our community!\n"
        "أهلاً بك في مجتمعنا!\n\n"
        "✦ Read the rules in " + ch_rules.mention + " | اقرأ القوانين\n"
        "✦ Earn points with `/points` | اجمع النقاط\n"
        "✦ Get VIP or PREMIUM with `/shop` | اشترِ رانك\n"
        "✦ Apply for staff with `/apply` | قدّم للإدارة\n"
        "✦ Link your Minecraft account with `/link` | اربط حسابك"
    )
    f = asset_file("banner.png")
    if f:
        e.set_image(url=f"attachment://{f.name}")
        await ch_welcome.send(embed=e, file=discord.File(f))
    else:
        await ch_welcome.send(embed=e)

    try:
        await ch_rules.purge(limit=5)
    except Exception:
        pass
    e = embed("✿ Server Rules | قوانين السيرفر", color=PINK)
    e.description = (
        "**1.** Respect all members and staff. | احترم الجميع.\n"
        "**2.** No spam, advertising or offensive content. | ممنوع السبام والإعلانات.\n"
        "**3.** No cheating, hacking or exploiting bugs. | ممنوع الغش والهاكات.\n"
        "**4.** No begging for ranks, items or money. | ممنوع التسول.\n"
        "**5.** Use the correct channels for each topic. | استخدم الروم الصحيح.\n"
        "**6.** Follow Discord Terms of Service at all times. | التزم بشروط ديسكورد.\n\n"
        "Breaking the rules leads to mute, kick or ban.\n"
        "مخالفة القوانين تؤدي إلى ميوت أو طرد أو حظر."
    )
    await ch_rules.send(embed=e)

    try:
        await ch_ranks.purge(limit=5)
    except Exception:
        pass
    e = embed("✿ Ranks & Points | الرانكات والنقاط", color=GOLD)
    e.description = (
        "**How to earn points | كيف تكسب النقاط**\n"
        "• Play **5 hours** in Minecraft → **+100 Points**\n"
        "• العب **5 ساعات** في ماينكرافت → **+100 نقطة**\n"
        "• Stay **6 hours** in Discord → **+100 Points**\n"
        "• ابقَ **6 ساعات** في الديسكورد → **+100 نقطة**\n\n"
        "**Ranks | الرانكات**\n"
        f"💎 **VIP** — {CFG.get('vip_price', 5000)} points | نقطة\n"
        f"👑 **PREMIUM** — {CFG.get('premium_price', 100000)} points | نقطة\n\n"
        "**Admin applications | التقديم الإداري**\n"
        "Use `/apply` | استخدم `/apply`\n\n"
        "Check your balance with `/points` and buy with `/shop`.\n"
        "اعرف نقاطك بـ `/points` واشترِ بـ `/shop`."
    )
    await ch_ranks.send(embed=e)

    try:
        await ch_server.purge(limit=5)
    except Exception:
        pass
    e = embed("✿ CheatCore Server | سيرفر شيت كور", color=0x55E68A)
    e.description = (
        "**Server IP | ايبي السيرفر**\n`play.cheatcore.gg`\n\n"
        "**How to join | طريقة الدخول**\n"
        "1. Open Minecraft 1.21.x | افتح ماينكرافت\n"
        "2. Multiplayer → Add Server | تعدد اللاعبين ثم إضافة سيرفر\n"
        "3. Paste the IP and join! | الصق الايبي وادخل!\n\n"
        "Minecraft chat is shown in " + ch_mcchat.mention + "\n"
        "شات ماينكرافت يظهر في " + ch_mcchat.mention
    )
    await ch_server.send(embed=e)

    try:
        await ch_apply.purge(limit=5)
    except Exception:
        pass
    e = embed("✿ Admin Applications | التقديم الإداري", color=GOLD)
    e.description = (
        "Want to join our staff team?\n"
        "Press the button below and fill the application form.\n\n"
        "تبي تنضم لفريق الإدارة؟\n"
        "اضغط الزر تحت وعبّي نموذج التقديم."
    )
    await ch_apply.send(embed=e, view=ApplyView())

    # Give the server owner the Owner role (above Admin)
    try:
        owner = g.owner
        if owner:
            if roles["owner"] not in owner.roles:
                await owner.add_roles(roles["owner"], reason="Server owner")
            if roles["admin"] in owner.roles:
                await owner.remove_roles(roles["admin"], reason="Owner role replaces Admin")
    except Exception as e:
        print("owner role error:", e, flush=True)


@bot.tree.command(name="setup", description="Build the whole CheatCore Discord server (admin only)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_cmd(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    await build_server(interaction.guild)
    await interaction.followup.send("✿ Done! The server layout is ready.\nتم تجهيز السيرفر!", ephemeral=True)


@setup_cmd.error
async def setup_error(interaction: discord.Interaction, error):
    if isinstance(error, app_commands.errors.MissingPermissions):
        await interaction.response.send_message("You need Administrator permission.\nتحتاج صلاحية Administrator.", ephemeral=True)
    else:
        await interaction.response.send_message(f"Error: {error}", ephemeral=True)


if __name__ == "__main__":
    token = CFG.get("token", "")
    if not token or token == "PUT_YOUR_BOT_TOKEN_HERE":
        print("Put your bot token in config.json first.")
        raise SystemExit(1)
    bot.run(token)
