import discord
from discord.ext import commands
import os
from dotenv import load_dotenv
import random
import asyncio
import logging
import datetime
import api
from minecraft_role import MinecraftRoleView
import json
import re

# Charge les variables d'environnement depuis le fichier .env
load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

# Définit les intents nécessaires pour le bot
# Activer Message Content Intent dans le portail développeur Discord.
intents = discord.Intents.default()
intents.message_content = True  # Nécessaire pour lire le contenu des messages

IGNORED_CHANNELS = [
    "690562112795312198",
    "1389951627787768020"
]
MINECRAFT_CHANNEL = "1301058580379865098"
SUGGESTION_CHANNELS = ["1565418572715524286", "1578554568537538580"]
EDIT_CHANNEL = "1578785400380723300"


# Définit le préfixe des commandes (par exemple, "!ping" pour appeler la commande "ping")
class BoatBot(commands.Bot):
    async def setup_hook(self):
        self.minecraft_role = MinecraftRoleView()
        self.add_view(self.minecraft_role)
        for command in ("scrap", "scrap_full"):
            self.remove_command(command)


bot = BoatBot(
    command_prefix="!",
    intents=intents,
    max_messages=128,
    member_cache_flags=discord.MemberCacheFlags.none()
)


# Événement lorsque le bot est prêt et connecté à Discord
@bot.event
async def on_ready():
    print(f'{bot.user} est connecté à Discord!')
    try:
        await bot.minecraft_role.publish(bot, int(MINECRAFT_CHANNEL))
    except (RuntimeError, discord.HTTPException, OSError):
        logging.getLogger(__name__).exception("Configuration du bouton Minecraft incomplète")

    for guild in bot.guilds:
        for channel in guild.text_channels:
            if "tests-bot" in channel.name.lower():  # Cherche un salon nommé "tests-bot"
                print(f"Salon 'tests-bot' trouvé dans {guild.name}")
                # await channel.send(f'Salut les gars ! {bot.user} est en ligne !')
                break  # Une fois trouvé, on sort
        else:
            print(f"Aucun salon 'tests-bot' trouvé sur le serveur {guild.name}")


@bot.event
async def on_message(message):
    # Important : Ignore les messages envoyés par le bot lui-même pour éviter les boucles infinies
    if message.author == bot.user:
        return
    assert type(message) is discord.Message  # Assure que le message est bien de type discord.Message

    ignored = str(message.channel.id) in IGNORED_CHANNELS

    # Convertit le contenu du message en minuscules pour une détection insensible à la casse
    message_content_lower = message.content.lower()

    # Vérifie si le bot est mentionné ou son nom utilisé
    if not ignored:
        if (message.guild and message.guild.me.display_name.lower() in message_content_lower) or bot.user.mention in message_content_lower:
            # Si le bot est mentionné ou son nom est utilisé, il répondra
            await message.reply("C'est moi ^^", mention_author=False)

    if "bite" in message_content_lower or "zizi" in message_content_lower or "queue" in message_content_lower or "couille" in message_content_lower:
        await message.add_reaction("🍆")  # Ajoute une réaction aubergine si un mot-clé est mentionné

    # Process la commande si elle vient de #minecraft-chat de la boucherie de papi
    if message.author.bot and str(message.channel.id) == MINECRAFT_CHANNEL:
        ctx = await bot.get_context(message)
        if ctx.valid:
            await bot.invoke(ctx)
        return

    # Très important : Permet aux commandes (comme !ping, !salut) de continuer à fonctionner
    await bot.process_commands(message)


# on_message_edit pour logguer les modifications de message
@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    """Envoie un embed dans un salon dédié lorsqu'un membre modifie un message."""
    # Ignore les messages du bot ou hors serveur (DM)
    if before.author == bot.user or after.guild is None:
        return

    # Évite de déclencher l'embed si seul l'aperçu de lien (embed) a été ajouté/modifié
    if before.content == after.content:
        return

    channel = after.guild.get_channel(int(EDIT_CHANNEL))
    if channel is None:
        channel = await bot.fetch_channel(int(EDIT_CHANNEL))

    if not isinstance(channel, (discord.TextChannel, discord.Thread)):
        return

    before_text = before.content or "*[Aucun contenu texte — pièce jointe ou embed]*"
    after_text = after.content or "*[Aucun contenu texte — pièce jointe ou embed]*"

    # Limite Discord pour la valeur d'un champ d'embed : 1024 caractères
    if len(before_text) > 1024:
        before_text = before_text[:1021] + "..."
    if len(after_text) > 1024:
        after_text = after_text[:1021] + "..."

    embed = discord.Embed(
        title="✏️ Message modifié",
        description=f"Un message de {after.author.mention} a été modifié dans {after.channel.mention}.",
        color=discord.Color.orange(),
        timestamp=discord.utils.utcnow(),
    )

    if after.author.display_avatar:
        embed.set_author(
            name=f"{after.author.display_name} ({after.author.name})",
            icon_url=after.author.display_avatar.url,
        )

    embed.add_field(name="Avant", value=before_text, inline=False)
    embed.add_field(name="Après", value=after_text, inline=False)
    embed.add_field(
        name="Lien",
        value=f"[Aller au message]({after.jump_url})",
        inline=False,
    )
    embed.set_footer(text=f"ID Auteur : {after.author.id} • ID Message : {after.id}")

    await channel.send(embed=embed)


# Commande simple : !ping
@bot.command(name="ping")
async def ping(ctx):
    """Répond avec 'Pong!' lorsque la commande !ping est appelée."""
    await ctx.send("Pong!")


# Commande pour saluer un utilisateur
@bot.command(name="salut")
async def salut(ctx):
    """Répond avec un message de salutation."""
    await ctx.send(f"Salut, {ctx.author.display_name} !")


# Commande pour donner l'heure actuelle
@bot.command(name="heure")
async def heure(ctx):
    """Affiche l'heure actuelle."""
    current_time = datetime.datetime.now().strftime("%H:%M:%S")
    await ctx.send(f"Il est actuellement {current_time}.")


# Commande pour lancer des dés (entrées : nombre de dés et nombre de faces)
@bot.command(name="lancer_des")
async def lancer_des(ctx, nombre_de_des: int = 1, nombre_de_faces: int = 6):
    """Lance un certain nombre de dés avec un nombre de faces spécifié. 
    Par défaut, lance 1 dé à 6 faces. 
    Usage : !lancer_des <nombre_de_des> <nombre_de_faces>"""
    if nombre_de_des < 1:
        await ctx.send("Veuillez entrer un nombre valide de dés (>= 1)")
        return
    if nombre_de_faces < 2:
        await ctx.send("Veuillez entrer un nombre valide de faces (>= 2)")
        return

    if nombre_de_des > 1000:
        return await ctx.send("Maximum 1000 dés.")
    total = sum(random.randint(1, nombre_de_faces) for _ in range(nombre_de_des))
    await ctx.send(f"Résultats du lancer de {nombre_de_des} dé{'s' if nombre_de_des > 1 else ''} à {nombre_de_faces} faces : {total}")


@bot.command(name="rizz")
async def rizz(ctx, *, user: discord.Member = None):
    """Fait un compliment à un utilisateur ou à soi-même.
    Si aucun utilisateur n'est mentionné, le compliment est fait à l'auteur du message.
    Usage : !rizz @utilisateur"""
    if user is None:
        user = ctx.author

    compliments = [
        "Ton père est un voleur, il a volé toutes les étoiles du ciel pour faire briller tes yeux.",
        "Si la beauté était un crime, tu serais en prison à vie.",
        "Excuse-moi, tu n'aurais pas l'heure ? Parce que quand je te vois, j'arrête le temps.",
        "Tes parents sont des as du jardinage, pas vrai ? Parce qu'ils ont réussi à faire pousser une fleur comme toi.",
        "Si j'avais un euro pour chaque fois que je pense à toi... bah j'aurais un euro, parce que je ne pense qu'à toi."
    ]

    compliment = random.choice(compliments)
    await ctx.send(f"{user.mention}, {compliment}")


@bot.command(name="anti_rizz")
async def anti_rizz(ctx, *, user: discord.Member = None):
    """Fait une blague à un utilisateur ou à soi-même.
    Si aucun utilisateur n'est mentionné, la blague est faite à l'auteur du message.
    Usage : !anti_rizz @utilisateur"""
    if user is None:
        user = ctx.author

    blagues = [
        "J'ai cru qu'il y avait un tremblement de terre, mais en fait c'était juste toi qui marchais.",
        "Ton père c'est pas un voleur ? Parce qu'il me doit 20 balles c't'enculé.",
        "Si la beauté était un crime, tu serais en prison. Mais pas à cause de ta beauté, juste parce que t'as attouché des mineures.",
        "Si j'avais un euro pour chaque fois que je pense à toi... bah je serai endetté."
    ]

    blague = random.choice(blagues)
    await ctx.send(f"{user.mention}, {blague}")


@bot.command(name="ta_mere")
async def ta_mere(ctx, *, user: discord.Member = None):
    """Fait une blague sur la mère d'un utilisateur ou à soi-même.
    Si aucun utilisateur n'est mentionné, la blague est faite à l'auteur du message.
    Usage : !ta_mere @utilisateur"""
    if user is None:
        user = ctx.author

    blagues_mere = [
        "Ta mère elle est tellement grosse qu'il y a un décalage horaire entre ses deux fesses.",
        "Ta mère elle est tellement grosse que quand elle se pèse il y a son numéro de téléphone qui s'affiche.",
        'Ta mère elle est tellement grosse que quand elle laisse traîner son string on demande "Qui a laissé traîner sa corde à sauter ?".',
        "Ta mère elle est tellement conne qu'elle croit que cunnilingus c'est un nuage.",
        "Ta mère c'est comme un caddie, une pièce est c'est reparti.",
        "Ta mère c'est comme la tour Eiffel, elle attire les touristes.",
        "Ta mère c'est comme un barbecue, on y met tous sa saucisse.",
        "Ta mère c'est comme un vampire, le jour elle dort, la nuit elle suce."
    ]

    blague_mere = random.choice(blagues_mere)
    await ctx.send(f"{user.mention}, {blague_mere}")


@bot.command(name="troll")
async def troll(ctx):
    """Envoie un GIF troll"""
    gifs_troll = [
        "https://tenor.com/6IPU.gif",
        "https://cdn.discordapp.com/attachments/1117046520487886898/1224384641407123548/IMG_1169.gif?ex=6835de8e&is=68348d0e&hm=e0b74d817f02b9e99410c6ab3af29477bf58eb691178a8c2210a923e1e17246b",
        "https://tenor.com/bXTQx.gif",
        "https://tenor.com/rRqKKcTsgmS.gif",
        "https://tenor.com/oKox3E4WHIc.gif"
    ]

    gif = random.choice(gifs_troll)
    await ctx.send(gif)


@bot.command(name="suggestion")
async def suggestion(ctx, *, suggestion_text: str):
    """Permet aux utilisateurs de soumettre des suggestions pour le bot.
    Usage : !suggestion <votre suggestion>"""
    if not suggestion_text:
        await ctx.send("Veuillez fournir une suggestion.")
        return

    await ctx.send(f"Merci pour votre suggestion : `{suggestion_text}`\nNous l'examinerons bientôt !")

    # Crée l'embed une seule fois avant la boucle
    embed = discord.Embed(
        title="💡 Nouvelle suggestion",
        description=suggestion_text,
        color=discord.Color.blurple()
    )
    embed.set_author(name=str(ctx.author), icon_url=ctx.author.display_avatar.url)
    embed.set_footer(text=f"ID de l'utilisateur : {ctx.author.id}")

    for channel_id in SUGGESTION_CHANNELS:
        try:
            target_channel = bot.get_channel(int(channel_id))

            if not target_channel:
                target_channel = await bot.fetch_channel(int(channel_id))

            if not isinstance(target_channel, discord.TextChannel):
                continue

            sent_message = await target_channel.send(embed=embed)
            await sent_message.add_reaction("👍")
            await sent_message.add_reaction("👎")

        except Exception as e:
            print(f"Erreur lors de l'envoi de la suggestion dans le salon {channel_id} : {e}")


# --- fonctionnalités api ---
@bot.command(name="stat")
async def stat(ctx, joueur: str, categorie: str, statistique: str):
    """Affiche une statistique précise d'un joueur Minecraft.
    Usage : !mstat <joueur> <categorie> <statistique>
    Exemple : !mstat NitneuKing custom play_time"""
    async with ctx.typing():
        valeur_brute, unit = await asyncio.to_thread(api.get_player_stat, joueur, categorie, statistique)

    if valeur_brute is not None:
        valeur_formatee = f"{api.formater_nombre(valeur_brute)} {unit}".strip()
        await ctx.send(f"📊 **{joueur}** -> `{categorie}/{statistique}` : **{valeur_formatee}**")
    else:
        await ctx.send(f"❌ Impossible de trouver des données pour **{joueur}** avec cette statistique.")


@bot.command(name="top")
async def top_stats(ctx, category: str, stat: str, *args):
    """
    Affiche le classement d'une statistique.
    Usage : !top <categorie> <statistique> [limit:X] [asc/desc] [ignorebots] [ignoreunknown]
    Exemple : !top custom deaths limit:5 asc ignoreunknown
    """
    limit = 3
    order = "desc"
    ignore_bots = True
    ignore_unknown = True

    for arg in args:
        arg_lower = arg.lower()
        if arg_lower.startswith("limit:"):
            try:
                limit = int(arg_lower.split(":")[1])
            except ValueError:
                pass
        elif arg_lower.isdigit():
            limit = int(arg_lower)
        elif arg_lower in ["asc", "desc"]:
            order = arg_lower
        elif arg_lower == "bots":
            ignore_bots = False
        elif arg_lower == "inconnus":
            ignore_unknown = False

    async with ctx.typing():
        players, unit = await asyncio.to_thread(
            api.get_stats_ranking, category, stat, limit=max(1, min(25, limit)), order=order,
            ignore_bots=ignore_bots, ignore_unknown=ignore_unknown
        )

    if players:
        lignes = []

        for p in players:
            valeur_formatee = api.formater_nombre(p["value"])
            if isinstance(valeur_formatee, (tuple, list)):
                val_str = f"{valeur_formatee[0]} {valeur_formatee[1]}".strip() if valeur_formatee[1] else str(valeur_formatee[0])
            else:
                val_str = str(valeur_formatee)

            unit_str = f" {unit}" if unit else ""
            nom_joueur = p.get("name", "Joueur Inconnu...")
            lignes.append(f"**#{p['rank']}** - {nom_joueur} : `{val_str}{unit_str}`")

        await ctx.send("\n".join(lignes))
    else:
        await ctx.send(f"❌ Impossible de récupérer le classement pour **{category}/{stat}**.")


# Commande pour afficher les informations du bot
@bot.command(name="info")
async def info(ctx):
    """Affiche des informations sur le bot."""
    embed = discord.Embed(title="Informations sur le Bot", description="Voici quelques informations sur ce bot.", color=discord.Color.blue())
    embed.add_field(name="Nom", value=bot.user.name, inline=True)
    embed.add_field(name="ID", value=bot.user.id, inline=True)
    embed.add_field(name="Version", value="1.0.0", inline=False)
    embed.set_thumbnail(url=bot.user.avatar.url if bot.user.avatar else "")
    await ctx.send(embed=embed)


# Commande pour afficher la liste des commandes disponibles
@bot.command(name="aide")
async def aide(ctx):
    """Affiche la liste des commandes disponibles."""
    embed = discord.Embed(title="Aide du Bot", description="Voici la liste des commandes disponibles :", color=discord.Color.green())
    commands_list = [f"{bot.command_prefix}{command.name} - {command.help}\n" for command in bot.commands if not command.hidden]
    embed.add_field(name="Commandes", value="\n".join(commands_list), inline=False)
    await ctx.send("\n".join(commands_list))

# FONCTIONNALITES DE MESSAGE


MESSAGE_LINK_REGEX = re.compile(
    r"^<?https?://(?:ptb\.|canary\.)?discord(?:app)?\.com/channels/(\d+|@me)/(\d+)/(\d+)>?$"
)


async def fetch_message_from_link(
    bot: commands.Bot,
    ctx: commands.Context,
    message_link: str,
) -> discord.Message | None:
    """
    Parse un lien de message Discord et récupère directement le message via son salon.
    Retourne None (et envoie un message d'erreur dans ctx) si le lien est invalide.
    """
    match = MESSAGE_LINK_REGEX.match(message_link.strip())
    if not match:
        await ctx.send(
            "Erreur : Lien de message invalide. Format attendu : "
            "`https://discord.com/channels/<ID_SERVEUR>/<ID_SALON>/<ID_MESSAGE>`"
        )
        return None

    _, channel_id_str, message_id_str = match.groups()
    channel_id = int(channel_id_str)
    message_id = int(message_id_str)

    try:
        channel = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)
    except (discord.NotFound, discord.Forbidden, discord.HTTPException):
        await ctx.send(f"Erreur : Salon avec l'ID `{channel_id}` introuvable ou inaccessible.")
        return None

    if not isinstance(channel, (discord.TextChannel, discord.Thread, discord.DMChannel, discord.GroupChannel)):
        await ctx.send(f"Erreur : Le salon avec l'ID `{channel_id}` ne permet pas de récupérer des messages.")
        return None

    try:
        return await channel.fetch_message(message_id)
    except discord.NotFound:
        await ctx.send(f"Erreur : Message avec l'ID `{message_id}` introuvable dans {getattr(channel, 'mention', channel_id)}.")
        return None
    except discord.Forbidden:
        await ctx.send(f"Erreur de permissions : Impossible de lire le message `{message_id}` dans ce salon.")
        return None


async def build_embed_from_attachment(
    ctx: commands.Context,
    base_dict: dict | None = None,
) -> tuple[discord.Embed | None, bool]:
    """
    Récupère et parse un fichier JSON attaché au message de la commande.
    Retourne (embed_ou_None, a_echoue).
    """
    json_attachment = next(
        (att for att in ctx.message.attachments if att.filename.lower().endswith(".json")),
        None,
    )
    if not json_attachment:
        return None, False

    try:
        raw_bytes = await json_attachment.read()
        data = json.loads(raw_bytes.decode("utf-8"))
    except UnicodeDecodeError:
        await ctx.send("Erreur : Le fichier JSON doit être encodé en UTF-8.")
        return None, True
    except json.JSONDecodeError as e:
        await ctx.send(f"Erreur : JSON invalide dans `{json_attachment.filename}` ({e}).")
        return None, True

    if not isinstance(data, dict):
        await ctx.send("Erreur : La racine du JSON doit être un objet (`{...}`).")
        return None, True

    embed_payload = data.get("embed") if isinstance(data.get("embed"), dict) else data

    if isinstance(embed_payload.get("color"), str):
        color_str = embed_payload["color"].strip().lstrip("#")
        if color_str.lower().startswith("0x"):
            color_str = color_str[2:]
        try:
            embed_payload = {**embed_payload, "color": int(color_str, 16)}
        except ValueError:
            await ctx.send("Erreur : La propriété `color` doit être un entier ou un code hexadécimal valide.")
            return None, True

    merged_dict = {**base_dict, **embed_payload} if base_dict is not None else embed_payload

    try:
        return discord.Embed.from_dict(merged_dict), False
    except Exception as e:
        await ctx.send(f"Erreur lors de la création de l'embed depuis le JSON : {e}")
        return None, True


def resolve_emoji(bot: commands.Bot, emoji_input: str) -> discord.Emoji | str:
    """
    Résout un emoji Unicode, un format <:nom:id>, un ID numérique ou un nom d'emoji
    parmi les serveurs du bot.
    """
    cleaned = emoji_input.strip()

    if cleaned.startswith("<") and cleaned.endswith(">") and ":" in cleaned:
        parts = cleaned.strip("<>").split(":")
        if len(parts) == 3 and parts[2].isdigit():
            custom = bot.get_emoji(int(parts[2]))
            return custom if custom else cleaned

    if cleaned.isdigit():
        custom = bot.get_emoji(int(cleaned))
        if custom:
            return custom

    name_lookup = cleaned.strip(":")
    custom_by_name = discord.utils.get(bot.emojis, name=name_lookup)
    if custom_by_name:
        return custom_by_name

    return cleaned


@bot.command(
    name="sendto",
    help="[ADMIN] Envoie un message ou un embed (via JSON) dans un salon par ID. Usage: !sendto <ID_SALON> [message] (+ fichier .json)",
    hidden=True,
)
@commands.is_owner()
async def send_message_to_channel(
    ctx: commands.Context,
    channel_id: int,
    *,
    message_content: str | None = None,
):
    try:
        target_channel = bot.get_channel(channel_id) or await bot.fetch_channel(channel_id)

        if not target_channel:
            await ctx.send(f"Erreur : Salon avec l'ID {channel_id} introuvable.")
            return

        if not isinstance(target_channel, discord.TextChannel):
            await ctx.send(f"Erreur : Le salon {target_channel.mention} (ID: {channel_id}) n'est pas un salon textuel.")
            return

        embed, failed = await build_embed_from_attachment(ctx)
        if failed:
            return

        if not message_content and not embed:
            await ctx.send("Erreur : Fournis un texte de message et/ou joins un fichier `.json` d'embed.")
            return

        await target_channel.send(content=message_content, embed=embed)
        await ctx.send(
            f"Message{' + embed' if embed else ''} envoyé dans le salon {target_channel.mention} "
            f"du serveur '{target_channel.guild.name}' !"
        )

    except discord.NotFound:
        await ctx.send(f"Erreur : Le salon avec l'ID {channel_id} n'a pas été trouvé.")
    except discord.Forbidden:
        await ctx.send(f"Erreur de permissions : Droits insuffisants pour accéder ou envoyer dans {channel_id}.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


@bot.command(
    name="respondto",
    help="[ADMIN] Répond à un message via son lien (avec texte et/ou JSON). Usage: !respondto <LIEN_MESSAGE> [message] (+ fichier .json)",
    hidden=True,
)
@commands.is_owner()
async def respond_to_message(
    ctx: commands.Context,
    message_link: str,
    *,
    response_content: str | None = None,
):
    try:
        target_message = await fetch_message_from_link(bot, ctx, message_link)
        if not target_message:
            return

        embed, failed = await build_embed_from_attachment(ctx)
        if failed:
            return

        if not response_content and not embed:
            await ctx.send("Erreur : Fournis un texte de réponse et/ou joins un fichier `.json` d'embed.")
            return

        await target_message.reply(
            content=response_content,
            embed=embed,
            mention_author=False,
        )
        guild_name = target_message.guild.name if target_message.guild else "DM"
        channel_ref = getattr(target_message.channel, "mention", str(target_message.channel.id))
        await ctx.send(
            f"Réponse{' + embed' if embed else ''} envoyée au message `{target_message.id}` "
            f"dans {channel_ref} ('{guild_name}') !"
        )

    except discord.Forbidden:
        await ctx.send("Erreur de permissions : Droits insuffisants pour répondre à ce message.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


@bot.command(
    name="edit",
    help="[ADMIN] Édite un message du bot via son lien (texte et/ou embed JSON). Usage: !edit <LIEN_MESSAGE> [nouveau_message] (+ fichier .json)",
    hidden=True,
)
@commands.is_owner()
async def edit_message_by_link(
    ctx: commands.Context,
    message_link: str,
    *,
    new_content: str | None = None,
):
    try:
        target_message = await fetch_message_from_link(bot, ctx, message_link)
        if not target_message:
            return

        if bot.user is None or target_message.author.id != bot.user.id:
            await ctx.send("Erreur : Impossible d'éditer ce message car il n'a pas été envoyé par le bot.")
            return

        has_json = any(att.filename.lower().endswith(".json") for att in ctx.message.attachments)
        if not new_content and not has_json:
            await ctx.send("Erreur : Fournis un nouveau texte et/ou joins un fichier `.json` pour modifier l'embed.")
            return

        base_embed_dict = target_message.embeds[0].to_dict() if (has_json and target_message.embeds) else None
        embed, failed = await build_embed_from_attachment(ctx, base_dict=base_embed_dict)
        if failed:
            return

        edit_kwargs: dict = {}
        if new_content is not None:
            edit_kwargs["content"] = None if new_content.strip().lower() in {"-clear", "none"} else new_content

        if embed is not None:
            edit_kwargs["embeds"] = [embed, *target_message.embeds[1:]] if target_message.embeds else [embed]

        await target_message.edit(**edit_kwargs)
        guild_name = target_message.guild.name if target_message.guild else "DM"
        channel_ref = getattr(target_message.channel, "mention", str(target_message.channel.id))
        await ctx.send(
            f"Message `{target_message.id}` modifié avec succès dans {channel_ref} ('{guild_name}') !"
        )

    except discord.Forbidden:
        await ctx.send("Erreur de permissions : Droits insuffisants pour éditer ce message.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


@bot.command(
    name="react",
    help="[ADMIN] Ajoute une réaction à un message via son lien. Usage: !react <LIEN_MESSAGE> <emote>",
    hidden=True,
)
@commands.is_owner()
async def react_to_message(
    ctx: commands.Context,
    message_link: str,
    emote: str,
):
    try:
        target_message = await fetch_message_from_link(bot, ctx, message_link)
        if not target_message:
            return

        resolved_emoji = resolve_emoji(bot, emote)
        await target_message.add_reaction(resolved_emoji)
        guild_name = target_message.guild.name if target_message.guild else "DM"
        channel_ref = getattr(target_message.channel, "mention", str(target_message.channel.id))
        await ctx.send(
            f"Réaction {resolved_emoji} ajoutée au message `{target_message.id}` "
            f"dans {channel_ref} ('{guild_name}') !"
        )

    except discord.HTTPException as e:
        await ctx.send(
            f"Erreur : Impossible d'ajouter la réaction `{emote}` (emoji invalide, introuvable ou inaccessible pour le bot) : {e}"
        )
    except discord.Forbidden:
        await ctx.send("Erreur de permissions : Le bot n'a pas la permission d'ajouter des réactions dans ce salon.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


@bot.command(
    name="remove_react",
    help="[ADMIN] Retire la réaction du bot sur un message via son lien. Usage: !remove_react <LIEN_MESSAGE> <emote>",
    hidden=True,
)
@commands.is_owner()
async def remove_reaction_from_message(
    ctx: commands.Context,
    message_link: str,
    emote: str,
):
    try:
        target_message = await fetch_message_from_link(bot, ctx, message_link)
        if not target_message:
            return

        if bot.user is None:
            await ctx.send("Erreur : Utilisateur du bot indisponible.")
            return

        resolved_emoji = resolve_emoji(bot, emote)
        await target_message.remove_reaction(resolved_emoji, bot.user)
        guild_name = target_message.guild.name if target_message.guild else "DM"
        channel_ref = getattr(target_message.channel, "mention", str(target_message.channel.id))
        await ctx.send(
            f"Réaction {resolved_emoji} retirée du message `{target_message.id}` "
            f"dans {channel_ref} ('{guild_name}') !"
        )

    except discord.HTTPException as e:
        await ctx.send(
            f"Erreur : Impossible de retirer la réaction `{emote}` (emoji invalide ou réaction absente) : {e}"
        )
    except discord.Forbidden:
        await ctx.send("Erreur de permissions : Le bot n'a pas les droits suffisants pour retirer cette réaction.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")

####### fonctionnalités de scrap


@bot.command(name="scrap", help="[ADMIN] scrappe l'intégralité des messages d'une personne spécifique sur un salon spécifique et stocke tous les messages dans un fichier texte", hidden=True)
@commands.is_owner()
async def scrap_messages(ctx, channel_id: int, user_id: int):
    """
    Scrappe tous les messages d'un utilisateur spécifique dans un salon donné et les stocke dans un fichier texte.
    Seul le propriétaire du bot peut l'utiliser.
    """
    try:
        target_channel = bot.get_channel(channel_id)

        if not target_channel:
            target_channel = await bot.fetch_channel(channel_id)

        if not target_channel:
            await ctx.send(f"Erreur : Salon avec l'ID {channel_id} introuvable.")
            return

        if not isinstance(target_channel, discord.TextChannel):
            await ctx.send(f"Erreur : Le salon {target_channel.mention} (ID: {channel_id}) n'est pas un salon textuel.")
            return

        target_user = await bot.fetch_user(user_id)
        if not target_user:
            await ctx.send(f"Erreur : Utilisateur avec l'ID {user_id} introuvable.")
            return

        messages = []
        async for message in target_channel.history(limit=None):
            if message.author.id == user_id:
                messages.append(f"[{message.created_at}] {message.author.name}: {message.content}")

        if not messages:
            await ctx.send(f"Aucun message trouvé de {target_user.name} dans le salon {target_channel.mention}.")
            return

        filename = f"messages_{target_user.name}_{channel_id}.txt"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("\n".join(messages))

        await ctx.send(f"Scrapping terminé ! {len(messages)} messages de {target_user.name} ont été sauvegardés dans le fichier '{filename}'.")

    except discord.NotFound:
        await ctx.send(f"Erreur : Le salon ou l'utilisateur spécifié n'a pas été trouvé.")
    except discord.Forbidden:
        await ctx.send(f"Erreur de permissions : Je n'ai pas les droits suffisants pour accéder au salon ou aux messages.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


@bot.command(name="scrap_full", help="[ADMIN] scrappe l'intégralité des messages de tout le monde sur un salon spécifique et stocke tous les messages dans un fichier texte", hidden=True)
@commands.is_owner()
async def scrap_full_channel(ctx, channel_id: int):
    """
    Scrappe tous les messages dans un salon donné et les stocke dans un fichier texte.
    Seul le propriétaire du bot peut l'utiliser.
    """
    try:
        target_channel = bot.get_channel(channel_id)

        if not target_channel:
            target_channel = await bot.fetch_channel(channel_id)

        if not target_channel:
            await ctx.send(f"Erreur : Salon avec l'ID {channel_id} introuvable.")
            return

        if not isinstance(target_channel, discord.TextChannel):
            await ctx.send(f"Erreur : Le salon {target_channel.mention} (ID: {channel_id}) n'est pas un salon textuel.")
            return

        messages = []
        async for message in target_channel.history(limit=None):
            messages.append(f"[{message.created_at}] {message.author.name}: {message.content}")

        if not messages:
            await ctx.send(f"Aucun message trouvé dans le salon {target_channel.mention}.")
            return

        filename = f"full_messages_channel_{channel_id}.txt"
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("\n".join(messages))

        await ctx.send(f"Scrapping terminé ! {len(messages)} messages ont été sauvegardés dans le fichier '{filename}'.")

    except discord.NotFound:
        await ctx.send(f"Erreur : Le salon spécifié n'a pas été trouvé.")
    except discord.Forbidden:
        await ctx.send(f"Erreur de permissions : Je n'ai pas les droits suffisants pour accéder au salon ou aux messages.")
    except Exception as e:
        await ctx.send(f"Une erreur inattendue est survenue : {e}")


# Exécute le bot avec le token
if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN manquant.")
    bot.run(TOKEN)