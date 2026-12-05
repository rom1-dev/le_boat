import asyncio
import logging
import os
from pathlib import Path

import discord

ROLE_NAME = "La Boucherie de Papy"
BUTTON_ID = "le-boat:minecraft-role:v1"
log = logging.getLogger(__name__)


def is_notification_role(role):
    return (
        role.name == ROLE_NAME
        and not role.managed
        and role.permissions.value == 0
        and all(channel.overwrites_for(role).is_empty() for channel in role.guild.channels)
    )


def has_minecraft_button(message):
    return any(
        component.custom_id == BUTTON_ID
        for row in message.components for component in row.children
        if isinstance(component, discord.Button)
    )


class MinecraftRoleView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.channel = None
        self.role_id = None
        self.locks = [asyncio.Lock() for _ in range(32)]
        self.setup_lock = asyncio.Lock()

    @discord.ui.button(label="Role Minecraft", custom_id=BUTTON_ID)
    async def toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.channel is None or interaction.channel_id != self.channel.id:
            await interaction.response.send_message("Bouton indisponible.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        guild = self.channel.guild
        async with self.locks[interaction.user.id % len(self.locks)]:
            role = guild.get_role(self.role_id)
            if role is None or not is_notification_role(role) or not role.is_assignable():
                await interaction.followup.send("Le rôle Minecraft est indisponible.", ephemeral=True)
                return

            try:
                member = await guild.fetch_member(interaction.user.id)
                if role in member.roles:
                    await member.remove_roles(role, reason="Bouton Minecraft")
                    reply = "Rôle Minecraft retiré."
                else:
                    await member.add_roles(role, reason="Bouton Minecraft")
                    reply = "Rôle Minecraft ajouté."
            except discord.HTTPException:
                log.exception("Impossible de modifier le rôle Minecraft")
                reply = "Impossible de modifier ton rôle pour le moment."
            await interaction.followup.send(reply, ephemeral=True)

    async def publish(self, bot, minecraft_channel_id):
        async with self.setup_lock:
            self.channel = None
            anchor = bot.get_channel(minecraft_channel_id)
            if not isinstance(anchor, discord.TextChannel):
                raise RuntimeError("Salon Minecraft de référence inaccessible")
            guild = anchor.guild
            channels = [channel for channel in guild.text_channels if channel.name == "give-role"]
            if len(channels) != 1:
                raise RuntimeError("Un seul salon #give-role est attendu")
            channel = channels[0]
            perms = channel.permissions_for(guild.me)
            if not (perms.view_channel and perms.send_messages and perms.read_message_history
                    and guild.me.guild_permissions.manage_roles):
                raise RuntimeError("Permissions manquantes dans #give-role ou Gestion des rôles")

            roles = [role for role in guild.roles if role.name == ROLE_NAME]
            if not roles:
                role = await guild.create_role(name=ROLE_NAME, permissions=discord.Permissions.none(),
                                               reason="Notifications Minecraft")
            elif len(roles) == 1 and is_notification_role(roles[0]):
                role = roles[0]
            else:
                raise RuntimeError("Rôle Minecraft existant ambigu ou doté de permissions")
            if not role.is_assignable():
                raise RuntimeError("Le rôle du bot doit être au-dessus du rôle Minecraft")

            state = Path(os.environ["STATE_DIRECTORY"]) / "minecraft-message"
            message = None
            if state.exists():
                try:
                    candidate = await channel.fetch_message(int(state.read_text().strip()))
                    if candidate.author.id == bot.user.id:
                        message = candidate
                except (ValueError, discord.NotFound):
                    pass
            if message is None:
                async for candidate in channel.history(limit=100):
                    if candidate.author.id == bot.user.id and has_minecraft_button(candidate):
                        message = candidate
                        break
            if message is None:
                message = await channel.send("Minecraft", view=self)
            elif message.content != "Minecraft" or not has_minecraft_button(message):
                await message.edit(content="Minecraft", view=self)
            temporary = state.with_suffix(".tmp")
            temporary.write_text(str(message.id))
            temporary.replace(state)
            self.role_id = role.id
            self.channel = channel
            log.info("Bouton Minecraft prêt : %s", message.jump_url)
