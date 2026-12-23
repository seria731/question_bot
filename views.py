import json
import discord

CONFIG_PREFIX = "QBOT_CONFIG:"

def get_guild_config(guild: discord.Guild) -> dict:
    for channel in guild.text_channels:
        if channel.topic and CONFIG_PREFIX in channel.topic:
            try:
                raw = channel.topic.split(CONFIG_PREFIX)[1].strip()
                return json.loads(raw)
            except Exception:
                continue
    return {}

class AnswerModal(discord.ui.Modal, title="質問への回答を入力"):
    answer_input = discord.ui.TextInput(
        label="回答内容",
        style=discord.TextStyle.paragraph,
        placeholder="ここに回答を入力してください...",
        required=True,
        max_length=1500
    )

    def __init__(self, nickname: str, question: str, answer_channel_id: int, original_message: discord.Message):
        super().__init__()
        self.nickname = nickname
        self.question = question
        self.answer_channel_id = answer_channel_id
        self.original_message = original_message

    async def on_submit(self, interaction: discord.Interaction):
        answer_channel = interaction.guild.get_channel(self.answer_channel_id)
        if not answer_channel:
            await interaction.response.send_message("❌ 質問回答チャンネルが見つかりません。`/setup` をやり直してください。", ephemeral=True)
            return

        embed = discord.Embed(title="💡 質問への回答", color=discord.Color.green())
        embed.add_field(name=f"📩 {self.nickname} さんからの質問", value=self.question, inline=False)
        embed.add_field(name="💬 回答", value=self.answer_input.value, inline=False)
        embed.set_footer(text=f"回答者: {interaction.user.display_name}")

        # フォーラムチャンネルの場合：新しいスレッド（投稿）を作成する
        if isinstance(answer_channel, discord.ForumChannel):
            clean_q = self.question.replace("\n", " ")[:90]
            thread_title = f"【Q&A】{clean_q}"
            await answer_channel.create_thread(name=thread_title, embed=embed)
        else:
            # 通常のテキストチャンネルの場合
            await answer_channel.send(embed=embed)

        if self.original_message and self.original_message.embeds:
            old_embed = self.original_message.embeds[0]
            old_embed.color = discord.Color.light_grey()
            old_embed.add_field(name="✅ 回答済み", value=self.answer_input.value, inline=False)
            await self.original_message.edit(embed=old_embed, view=None)

        await interaction.response.send_message("✅ 回答チャンネルに送信しました！", ephemeral=True)

class AdminAnswerView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="回答する", style=discord.ButtonStyle.primary, custom_id="qbot:admin_answer_btn")
    async def answer_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = get_guild_config(interaction.guild)
        answer_ch_id = config.get("answer_id")
        if not answer_ch_id:
            await interaction.response.send_message("❌ 先に `/setup` でチャンネルを設定してください。", ephemeral=True)
            return

        if not interaction.message.embeds:
            await interaction.response.send_message("❌ 質問データが見つかりません。", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        nickname = embed.fields[0].value if len(embed.fields) > 0 else "匿名"
        question = embed.fields[1].value if len(embed.fields) > 1 else ""

        modal = AnswerModal(
            nickname=nickname,
            question=question,
            answer_channel_id=answer_ch_id,
            original_message=interaction.message
        )
        await interaction.response.send_modal(modal)

class QuestionModal(discord.ui.Modal, title="質問フォーム"):
    nickname_input = discord.ui.TextInput(
        label="ニックネーム",
        style=discord.TextStyle.short,
        placeholder="例：名無しのリスナー",
        required=True,
        max_length=50
    )
    question_input = discord.ui.TextInput(
        label="質問内容",
        style=discord.TextStyle.paragraph,
        placeholder="聞きたいことを入力してください...",
        required=True,
        max_length=1000
    )

    async def on_submit(self, interaction: discord.Interaction):
        config = get_guild_config(interaction.guild)
        admin_ch_id = config.get("admin_id")
        if not admin_ch_id:
            await interaction.response.send_message("❌ 管理者チャンネルが未設定です。管理者に `/setup` の実行を依頼してください。", ephemeral=True)
            return

        admin_channel = interaction.guild.get_channel(admin_ch_id)
        if not admin_channel:
            await interaction.response.send_message("❌ 管理者チャンネルが見つかりません。", ephemeral=True)
            return

        nickname = self.nickname_input.value
        question = self.question_input.value

        embed = discord.Embed(
            title=f"📬 {nickname} さんから質問がきました！",
            color=discord.Color.orange()
        )
        embed.add_field(name="ニックネーム", value=nickname, inline=False)
        embed.add_field(name="質問内容", value=question, inline=False)

        await admin_channel.send(embed=embed, view=AdminAnswerView())
        await interaction.response.send_message("✅ 質問を送信しました！回答をお待ちください。", ephemeral=True)

class AskButtonView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="質問する", style=discord.ButtonStyle.success, emoji="✉️", custom_id="qbot:ask_btn")
    async def ask_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(QuestionModal())

class SetupView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=180)
        self.reception_channel = None
        self.admin_channel = None
        self.answer_channel = None

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        channel_types=[discord.ChannelType.text],
        placeholder="① 質問受付チャンネルを選択",
        row=0
    )
    async def select_reception(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        self.reception_channel = select.values[0]
        await interaction.response.defer()

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        channel_types=[discord.ChannelType.text],
        placeholder="② 質問確認【管理者用】チャンネルを選択",
        row=1
    )
    async def select_admin(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        self.admin_channel = select.values[0]
        await interaction.response.defer()

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        channel_types=[discord.ChannelType.forum, discord.ChannelType.text],
        placeholder="③ 質問回答チャンネル（フォーラム可）を選択",
        row=2
    )
    async def select_answer(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        self.answer_channel = select.values[0]
        await interaction.response.defer()

    @discord.ui.button(label="設定を保存する", style=discord.ButtonStyle.primary, row=3)
    async def save_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not (self.reception_channel and self.admin_channel and self.answer_channel):
            await interaction.response.send_message("⚠️ 3つすべてのチャンネルを選択してから保存を押してください。", ephemeral=True)
            return

        admin_ch = interaction.guild.get_channel(self.admin_channel.id)
        config_data = {
            "reception_id": self.reception_channel.id,
            "admin_id": self.admin_channel.id,
            "answer_id": self.answer_channel.id
        }
        new_topic = f"{CONFIG_PREFIX}{json.dumps(config_data)}"

        try:
            await admin_ch.edit(topic=new_topic)
        except discord.Forbidden:
            await interaction.response.send_message("❌ Botに「チャンネルの管理」権限がないため設定を保存できませんでした。", ephemeral=True)
            return

        await interaction.response.edit_message(
            content=(
                f"✅ **設定を保存しました！**\n"
                f"・質問受付：{self.reception_channel.mention}\n"
                f"・質問確認【管理者用】：{self.admin_channel.mention}\n"
                f"・質問回答：{self.answer_channel.mention}\n\n"
                f"次に質問受付チャンネルで `/question` を実行してボタンを設置してください。"
            ),
            view=None
        )
