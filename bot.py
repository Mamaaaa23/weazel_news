import os
from dotenv import load_dotenv
import discord
from discord.ext import commands
import json
import asyncio
from datetime import datetime

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN not set. Put it in a .env file or environment variables.")

GUILD_ID = int(os.getenv("GUILD_ID", "1375186530003452106"))        # ID du serveur
CATEGORY_ID = int(os.getenv("CATEGORY_ID", "1467486761780510965"))  # ID catégorie tickets
STAFF_ROLE_ID = int(os.getenv("STAFF_ROLE_ID", "1375187742211969075"))   # Rôle staff

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.dm_messages = True

bot = commands.Bot(command_prefix=['/', '!'], intents=intents)

TICKETS_FILE = "tickets.json"

def load_tickets():
    try:
        with open(TICKETS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        # keys saved as strings, convert back to int
        return {int(k): v for k, v in data.items()}
    except FileNotFoundError:
        return {}
    except Exception as e:
        print("Erreur en chargeant les tickets:", e)
        return {}


def save_tickets():
    try:
        with open(TICKETS_FILE, 'w', encoding='utf-8') as f:
            json.dump({str(k): v for k, v in tickets.items()}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Erreur en sauvegardant les tickets:", e)


tickets = load_tickets()       # user_id -> channel_id
ping_wait = set()  # channels à ping au prochain message client

# ────────────── BOT READY ──────────────
@bot.event
async def on_ready():
    print(f"✅ Bot connecté : {bot.user}")

    # Set presence/status
    try:
        activity = discord.Activity(type=discord.ActivityType.watching, name="MP --> TICKET")
        await bot.change_presence(activity=activity, status=discord.Status.online)
    except Exception as e:
        print("Impossible de définir le statut:", e)

    # Verify configured IDs and bot permissions
    guild = bot.get_guild(GUILD_ID)
    if guild is None:
        print(f"⚠️ Guild with ID {GUILD_ID} not found or bot is not in that guild")
    else:
        # Check category
        category = guild.get_channel(CATEGORY_ID)
        if category is None:
            print(f"⚠️ Category with ID {CATEGORY_ID} not found in guild {guild.name} ({guild.id})")
        elif not isinstance(category, discord.CategoryChannel):
            print(f"⚠️ Channel with ID {CATEGORY_ID} is not a Category (found {type(category).__name__})")
        else:
            print(f"✅ Category found: {category.name} ({category.id})")

        # Check staff role
        role = guild.get_role(STAFF_ROLE_ID)
        if role is None:
            print(f"⚠️ Role with ID {STAFF_ROLE_ID} not found in guild {guild.name} ({guild.id})")
        else:
            print(f"✅ Staff role found: {role.name} ({role.id})")

        # Check bot member and important permissions
        bot_member = guild.get_member(bot.user.id) or guild.me
        if bot_member is None:
            print(f"⚠️ Could not fetch bot member in guild {guild.name}")
        else:
            perms = bot_member.guild_permissions
            print(f"🔐 Bot permissions: manage_channels={perms.manage_channels}, manage_messages={perms.manage_messages}, send_messages={perms.send_messages}")

    # Validate tickets (remove mappings whose channels were deleted)
    changed = False
    for user_id, channel_id in list(tickets.items()):
        if guild is None or guild.get_channel(channel_id) is None:
            print(f"Ticket stale supprimé pour user {user_id} (channel {channel_id} manquant)")
            del tickets[user_id]
            changed = True
    if changed:
        save_tickets()

# ────────────── MP CLIENT ──────────────
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # MP → création / réponse ticket
    if isinstance(message.channel, discord.DMChannel):
        guild = bot.get_guild(GUILD_ID)
        category = guild.get_channel(CATEGORY_ID)

        # reuse existing ticket channel when possible
        if message.author.id in tickets:
            channel = guild.get_channel(tickets[message.author.id])
            if channel is None:
                # channel was deleted, create a new one
                channel = await guild.create_text_channel(
                    name=f"ticket-{message.author.name}-{message.author.id}",
                    category=category
                )
                tickets[message.author.id] = channel.id
                save_tickets()

                # send an embed to the ticket channel
                emb = discord.Embed(title="🎫 Nouveau ticket (recréé)", description=message.content or "(aucun contenu)", color=discord.Color.blue(), timestamp=message.created_at)
                emb.set_author(name=f"{message.author}", icon_url=getattr(message.author.display_avatar, 'url', None))
                emb.add_field(name="User ID", value=str(message.author.id), inline=True)
                if message.attachments:
                    att = '\n'.join(a.url for a in message.attachments)
                    emb.add_field(name="Pièces jointes", value=att, inline=False)
                await channel.send(embed=emb)
            else:
                # client message embed
                emb = discord.Embed(description=message.content or "(aucun contenu)", color=discord.Color.green(), timestamp=message.created_at)
                emb.set_author(name=f"Client — {message.author}", icon_url=getattr(message.author.display_avatar, 'url', None))
                if message.attachments:
                    emb.add_field(name="Pièces jointes", value='\n'.join(a.url for a in message.attachments), inline=False)
                await channel.send(embed=emb)

                if channel.id in ping_wait:
                    await channel.send("@here 🔔 Le client a répondu")
                    ping_wait.remove(channel.id)
        else:
            channel = await guild.create_text_channel(
                name=f"ticket-{message.author.name}-{message.author.id}",
                category=category
            )
            tickets[message.author.id] = channel.id
            save_tickets()

            # send an embed for the new ticket
            emb = discord.Embed(title="🎫 Nouveau ticket", description=message.content or "(aucun contenu)", color=discord.Color.blue(), timestamp=message.created_at)
            emb.set_author(name=f"{message.author}", icon_url=getattr(message.author.display_avatar, 'url', None))
            emb.add_field(name="User ID", value=str(message.author.id), inline=True)
            if message.attachments:
                emb.add_field(name="Pièces jointes", value='\n'.join(a.url for a in message.attachments), inline=False)
            await channel.send(embed=emb)

            try:
                await message.author.send("✅ Votre ticket a été créé. Un membre du staff va vous répondre ici.")
            except Exception:
                pass

    await bot.process_commands(message)

# ────────────── /r ──────────────
@bot.command()
async def r(ctx, *, message: str = None):
    if ctx.channel.id not in tickets.values():
        return

    # Permission check: staff role or manage_messages
    if not (any(r.id == STAFF_ROLE_ID for r in ctx.author.roles) or ctx.author.guild_permissions.manage_messages):
        await ctx.send("❌ Vous n'avez pas la permission d'utiliser cette commande.")
        return

    if not message and not ctx.message.attachments:
        await ctx.send("❌ Veuillez fournir un message ou une pièce jointe.")
        return

    user_id = next(k for k, v in tickets.items() if v == ctx.channel.id)
    user = await bot.fetch_user(user_id)

    content = message or ""
    if ctx.message.attachments:
        att_urls = '\n'.join(a.url for a in ctx.message.attachments)
        content = (content + '\n' + att_urls).strip()

    try:
        # send embed DM to user
        emb = discord.Embed(title="Réponse du staff", description=content or "(aucun contenu)", color=discord.Color.blurple(), timestamp=datetime.utcnow())
        emb.set_author(name=ctx.author.display_name, icon_url=getattr(ctx.author.display_avatar, 'url', None))
        if ctx.message.attachments:
            emb.add_field(name="Pièces jointes", value='\n'.join(a.url for a in ctx.message.attachments), inline=False)
        await user.send(embed=emb)

        # log embed in ticket channel
        log = discord.Embed(title="Message envoyé au client", description=content or "(aucun contenu)", color=discord.Color.blurple(), timestamp=datetime.utcnow())
        log.set_author(name=ctx.author.display_name, icon_url=getattr(ctx.author.display_avatar, 'url', None))
        log.add_field(name="Destinataire", value=f"{user} (`{user.id}`)", inline=True)
        if ctx.message.attachments:
            log.add_field(name="Pièces jointes", value='\n'.join(a.url for a in ctx.message.attachments), inline=False)
        await ctx.send(embed=log)
        await ctx.send("✅ Réponse envoyée")
    except Exception as e:
        print("Erreur en envoyant le message au client:", e)
        await ctx.send("❌ Impossible d'envoyer le message au client")

# ────────────── /perso ──────────────
@bot.command()
async def perso(ctx, choix: int):
    messages = {
        1: "Bonjour, votre ticket a bien été pris en charge.",
        2: "Merci pour votre message, un membre du staff vous répond rapidement.",
        3: "Votre demande est en cours de traitement."
    }

    # Ensure this command is used inside a ticket channel
    if ctx.channel.id not in tickets.values():
        await ctx.send("❌ Ce canal n'est pas un ticket")
        return

    # Permission check: staff role or manage_messages
    if not (any(r.id == STAFF_ROLE_ID for r in ctx.author.roles) or ctx.author.guild_permissions.manage_messages):
        await ctx.send("❌ Vous n'avez pas la permission d'utiliser cette commande.")
        return

    if choix not in messages:
        await ctx.send("❌ Message invalide")
        return

    try:
        user_id = next(k for k, v in tickets.items() if v == ctx.channel.id)
    except StopIteration:
        await ctx.send("❌ Mapping du ticket introuvable. Contactez un administrateur.")
        return

    user = await bot.fetch_user(user_id)

    try:
        emb = discord.Embed(title="Réponse du staff", description=messages[choix], color=discord.Color.blurple(), timestamp=datetime.utcnow())
        emb.set_author(name=ctx.author.display_name, icon_url=getattr(ctx.author.display_avatar, 'url', None))
        await user.send(embed=emb)

        # log in channel
        log = discord.Embed(title="Message prédéfini envoyé", description=messages[choix], color=discord.Color.blurple(), timestamp=datetime.utcnow())
        log.set_author(name=ctx.author.display_name, icon_url=getattr(ctx.author.display_avatar, 'url', None))
        log.add_field(name="Destinataire", value=f"{user} (`{user.id}`)", inline=True)
        await ctx.send(embed=log)
        await ctx.send("📨 Message prédéfini envoyé")
    except Exception as e:
        print("Erreur en envoyant le message prédéfini :", e)
        await ctx.send("❌ Impossible d'envoyer le message au client")

# ────────────── /close ──────────────
@bot.command()
async def close(ctx, *, reason: str = None):
    if ctx.channel.id not in tickets.values():
        await ctx.send("❌ Ce canal n'est pas un ticket")
        return

    # Permission: staff role or manage_messages
    if not (any(r.id == STAFF_ROLE_ID for r in ctx.author.roles) or ctx.author.guild_permissions.manage_messages):
        await ctx.send("❌ Vous n'avez pas la permission pour fermer ce ticket.")
        return

    user_id = next(k for k, v in tickets.items() if v == ctx.channel.id)
    user = await bot.fetch_user(user_id)

    try:
        msg = f"🔒 Votre ticket a été fermé par {ctx.author}."
        if reason:
            msg += f"\nRaison : {reason}"
        await user.send(msg)
    except Exception as e:
        print("Impossible d'envoyer le DM de fermeture:", e)

    # remove mapping and persist
    del tickets[user_id]
    save_tickets()

    await ctx.send("✅ Ticket fermé. Suppression du salon dans 5 secondes...")
    await asyncio.sleep(5)
    try:
        await ctx.channel.delete()
    except Exception as e:
        print("Erreur suppression canal:", e)

# ────────────── /ping ──────────────
@bot.command()
async def ping(ctx):
    ping_wait.add(ctx.channel.id)
    await ctx.send("🔔 Vous serez ping à la prochaine réponse du client")

bot.run(TOKEN)
