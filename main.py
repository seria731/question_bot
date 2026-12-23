import os
import asyncio
from aiohttp import web
import discord
from discord import app_commands
from discord.ext import commands
from views import get_guild_config, SetupView, AskButtonView, AdminAnswerView

class QuestionBot(commands.Bot): 
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        self.add_view(AskButtonView())
        self.add_view(AdminAnswerView())
        await self.tree.sync()

bot = QuestionBot()

@bot.tree.command(name="setup", description="質問受付・確認・回答チャンネルを設定します（管理者のみ）")
@app_commands.default_permissions(administrator=True)
async def setup_cmd(interaction: discord.Interaction):
    await interaction.response.send_message(
        "使用する3つのチャンネルをそれぞれ選択して「設定を保存する」を押してください。",
        view=SetupView(),
        ephemeral=True
    )

@bot.tree.command(name="question", description="「質問する」ボタンをこのチャンネルに設置します（管理者のみ）")
@app_commands.default_permissions(administrator=True)
async def question_cmd(interaction: discord.Interaction):
    config = get_guild_config(interaction.guild)
    if not config:
        await interaction.response.send_message("⚠️ 先に `/setup` でチャンネル設定を行ってください。", ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)
    await interaction.delete_original_response()

    await interaction.channel.send(
        content="質問がある方は、下の「質問する」ボタンを押して送信してください！！",
        view=AskButtonView()
    )

async def health_check(request):
    return web.Response(text="Bot is alive!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

async def main():
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise ValueError("環境変数 DISCORD_TOKEN が設定されていません。")
    async with bot:
        await start_web_server()
        await bot.start(token)

if __name__ == "__main__":
    asyncio.run(main())
