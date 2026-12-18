import discord
from discord.ext import commands
from discord import app_commands
import json
import os

# Configuração de Intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

ARQUIVO_DADOS = "dados_apostas.json"

def carregar_dados():
    if os.path.exists(ARQUIVO_DADOS):
        with open(ARQUIVO_DADOS, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"saldos": {}, "filas": {}}

def salvar_dados(dados):
    with open(ARQUIVO_DADOS, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=4, ensure_ascii=False)

dados = carregar_dados()

def obter_saldo(user_id: str) -&gt; float:
    return dados["saldos"].get(user_id, 0.0)

def atualizar_saldo(user_id: str, valor: float):
    dados["saldos"][user_id] = round(obter_saldo(user_id) + valor, 2)
    salvar_dados(dados)

# View com botões interativos para entrar/sair da fila
class FilaApostaView(discord.ui.View):
    def __init__(self, modo: str, valor: float, max_jogadores: int):
        super().__init__(timeout=None)
        self.modo = modo
        self.valor = valor
        self.max_jogadores = max_jogadores
        self.jogadores = []

    def criar_embed(self):
        lista = "\n".join([f"&lt;@{uid}&gt;" for uid in self.jogadores]) or "Ninguém na fila ainda."
        embed = discord.Embed(
            title=f"🔥 Apostado Free Fire — {self.modo}",
            description=(
                f"**Valor da aposta:** R$ {self.valor:.2f}\n"
                f"**Vagas:** {len(self.jogadores)}/{self.max_jogadores}\n\n"
                f"**Jogadores na fila:**\n{lista}"
            ),
            color=discord.Color.orange()
        )
        return embed

    @discord.ui.button(label="Entrar na Fila", style=discord.ButtonStyle.green, emoji="✅")
    async def entrar(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = str(interaction.user.id)
        if uid in self.jogadores:
            await interaction.response.send_message("Você já está nesta fila.", ephemeral=True)
            return
        if obter_saldo(uid) &lt; self.valor:
            await interaction.response.send_message(
                f"Saldo insuficiente! Você tem R$ {obter_saldo(uid):.2f} e precisa de R$ {self.valor:.2f}.",
                ephemeral=True
            )
            return
        if len(self.jogadores) &gt;= self.max_jogadores:
            await interaction.response.send_message("A fila já está cheia!", ephemeral=True)
            return

        self.jogadores.append(uid)
        await interaction.response.edit_message(embed=self.criar_embed(), view=self)

        if len(self.jogadores) == self.max_jogadores:
            for j_id in self.jogadores:
                atualizar_saldo(j_id, -self.valor)
            premio_total = self.valor * self.max_jogadores
            mencoes = " ".join([f"&lt;@{j_id}&gt;" for j_id in self.jogadores])
            await interaction.followup.send(
                f"🎮 **Partida fechada ({self.modo})!** {mencoes}\n"
                f"Valor descontado de cada jogador. Prêmio total em jogo: **R$ {premio_total:.2f}**.\n"
                f"Um mediador/admin deve usar `/vencedor` após a sala terminar."
            )
            self.jogadores.clear()
            await interaction.message.edit(embed=self.criar_embed(), view=self)

    @discord.ui.button(label="Sair da Fila", style=discord.ButtonStyle.red, emoji="❌")
    async def sair(self, interaction: discord.Interaction, button: discord.ui.Button):
        uid = str(interaction.user.id)
        if uid not in self.jogadores:
            await interaction.response.send_message("Você não está nesta fila.", ephemeral=True)
            return
        self.jogadores.remove(uid)
        await interaction.response.edit_message(embed=self.criar_embed(), view=self)

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Bot conectado como {bot.user}")

# Comandos Slash (/)
@bot.tree.command(name="saldo", description="Consulta seu saldo ou o de outro jogador")
async def saldo(interaction: discord.Interaction, usuario: discord.Member = None):
    alvo = usuario or interaction.user
    valor = obter_saldo(str(alvo.id))
    await interaction.response.send_message(f"💰 Saldo de {alvo.mention}: **R$ {valor:.2f}**", ephemeral=True)

@bot.tree.command(name="adicionar_saldo", description="[Admin] Adiciona saldo a um jogador após pagamento")
@app_commands.checks.has_permissions(administrator=True)
async def adicionar_saldo(interaction: discord.Interaction, usuario: discord.Member, valor: float):
    if valor &lt;= 0:
        await interaction.response.send_message("O valor deve ser maior que zero.", ephemeral=True)
        return
    atualizar_saldo(str(usuario.id), valor)
    await interaction.response.send_message(
        f"✅ Adicionado **R$ {valor:.2f}** ao saldo de {usuario.mention}. Novo saldo: **R$ {obter_saldo(str(usuario.id)):.2f}**."
    )

@bot.tree.command(name="criar_fila", description="[Admin] Cria um painel de aposta de Free Fire")
@app_commands.checks.has_permissions(administrator=True)
@app_commands.choices(modo=[
    app_commands.Choice(name="1v1 (X1)", value="1v1"),
    app_commands.Choice(name="2v2", value="2v2"),
    app_commands.Choice(name="4v4", value="4v4"),
])
async def criar_fila(interaction: discord.Interaction, modo: app_commands.Choice[str], valor: float):
    vagas = {"1v1": 2, "2v2": 4, "4v4": 8}[modo.value]
    view = FilaApostaView(modo=modo.value, valor=valor, max_jogadores=vagas)
    await interaction.response.send_message(embed=view.criar_embed(), view=view)

@bot.tree.command(name="vencedor", description="[Admin] Paga o prêmio ao vencedor (ou capitão do time vencedor)")
@app_commands.checks.has_permissions(administrator=True)
async def vencedor(interaction: discord.Interaction, ganhador: discord.Member, premio: float):
    atualizar_saldo(str(ganhador.id), premio)
    await interaction.response.send_message(
        f"🏆 Parabéns {ganhador.mention}! Prêmio de **R$ {premio:.2f}** creditado no saldo."
    )

# Substitua pelo token do seu bot no Discord Developer Portal
bot.run("SEU_TOKEN_AQUI")

