import json
import re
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

        # 2枚目の画像と同じデザイン（普通のテキストメッセージ）
        post_content = (
            f"@everyone\n"
            f"📢 **{self.nickname}さん、回答しました！**\n\n"
            f"**【質問内容】**\n"
            f"{self.question}\n\n"
            f"**【回答】**\n"
            f"{self.answer_input.value}"
        )

        # フォーラムチャンネルの場合：新しいスレッド（投稿）を作成する
        if isinstance(answer_channel, discord.ForumChannel):
            clean_q = self.question.replace("\n", " ")[:90]
            thread_title = f"【Q&A】{clean_q}"
            await answer_channel.create_thread(name=thread_title, content=post_content)
        else:
            await answer_channel.send(content=post_content)

        # 管理チャンネル側のメッセージを更新（回答済みに変更・ボタン消去）
        if self.original_message:
            updated_content = (
                f"{self.original_message.content}\n\n"
                f"✅ **回答済み**\n"
                f"{self.answer_input.value}"
            )
            await self.original_message.edit(content=updated_content, view=None)

       await interaction.response.defer(ephemeral=True)
        await interaction.delete_original_response()

class AdminAnswerView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="回答する", style=discord.ButtonStyle.primary, emoji="📮", custom_id="qbot:admin_answer_btn")
    async def answer_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        config = get_guild_config(interaction.guild)
        answer_ch_id = config.get("answer_id")
        if not answer_ch_id:
            await interaction.response.send_message("❌ 先に `/setup` でチャンネルを設定してください。", ephemeral=True)
            return

        # メッセージ本文からニックネームと質問内容を取り出す
        text = interaction.message.content
        match = re.search(r"\*\*ニックネーム：\*\*\s*(.+?)\n\*\*質問内容：\*\*\n([\s\S]+)", text)
        if not match:
            await interaction.response.send_message("❌ 質問データの読み取りに失敗しました。", ephemeral=True)
            return

        nickname = match.group(1).strip()
        question = match.group(2).strip()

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
        placeholder="例：パンダ",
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

        # 3枚目の画像と同じデザイン（普通のテキストメッセージ）
        admin_content = (
            f"@everyone\n"
            f"📩 **新しい質問が届きました！**\n"
            f"**ニックネーム：** {nickname}\n"
            f"**質問内容：**\n"
            f"{question}"
        )

        await admin_channel.send(content=admin_content, view=AdminAnswerView())
        await interaction.response.defer(ephemeral=True)
        await interaction.delete_original_response()

class AskButtonView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="質問する", style=discord.ButtonStyle.primary, emoji="💬", custom_id="qbot:ask_btn")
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
