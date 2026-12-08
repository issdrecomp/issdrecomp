<p align="center">
  <img src="ISSDeluxeRecomp/launcher_assets/img/title_logo.png" alt="ISS Deluxe Recomp" width="560">
</p>

# ISS Deluxe Recomp

**International Superstar Soccer Deluxe**, o clássico de futebol do PlayStation 1, rodando
como um programa de PC de verdade (sem emulador) no Windows, no Linux e no Mac.

Vem com **tradução para português**, **tela larga**, filtros de TV antiga, até **240 fps**
e um editor de times, uniformes e estádios.

> ⚠️ **O jogo não vem junto.** Você precisa ter o **seu próprio** ISS Deluxe em arquivo
> (versão europeia). O instalador monta o jogo no seu computador a partir desse arquivo.

---

## Antes de começar

Confira se você tem tudo:

- ✅ **O arquivo do jogo**: um `.zip`, ou uma pasta com o par `.bin` + `.cue`, da **versão europeia**
  (código **SLES-00511**). [Como saber se o meu serve?](#o-meu-arquivo-do-jogo-serve)
- ✅ **4 GB livres** no computador
- ✅ **Internet** durante a instalação (o Git **não** é necessário)
- ✅ **De 20 a 45 minutos** (23 min num PC de 8 núcleos). Quase todo o tempo é só esperar.

Agora escolha o seu sistema e siga os passos **na ordem**:

| [🪟 **Windows**](#-windows) | [🐧 **Linux**](#-linux) | [🍎 **Mac**](#-mac) |
|:---:|:---:|:---:|

---

## 🪟 Windows

*Windows 10 ou 11.*

### Passo 1: baixe o pacote

Clique para baixar: **[iss-deluxe-recomp.zip](https://github.com/issdrecomp/issdrecomp/releases/latest/download/iss-deluxe-recomp.zip)**
(uns 40 MB). Ele vai para a pasta **Downloads**.

### Passo 2: extraia

1. Abra a pasta **Downloads**, clique com o **botão direito** em `iss-deluxe-recomp.zip` e
   escolha **Extrair Tudo...**.
2. No campo do destino, apague o que estiver escrito e digite **`C:\Jogos`**. Clique em
   **Extrair**.

Isso cria a pasta **`C:\Jogos\iss-deluxe`**. Um caminho curto como esse evita problemas na
compilação (o Windows tem limite para o tamanho dos caminhos), e fora da Área de Trabalho
e de Documentos o OneDrive não tenta sincronizar os 4 GB do jogo montado.

### Passo 3: abra o instalador

Abra a pasta **`C:\Jogos\iss-deluxe`** e clique duas vezes em **`Install.bat`**.

> Se aparecer **"O Windows protegeu o computador"**, clique em **Mais informações** e depois
> em **Executar assim mesmo**. O aviso aparece com qualquer programa baixado da internet que
> não é de uma empresa.

Abre a janela do instalador, no idioma do Windows. Para trocar entre **português**,
**inglês** e **espanhol**, use a lista no canto de cima, à direita.

### Passo 4: escolha o jogo e instale

1. Em **"1. Onde está o jogo original?"**, marque o que você tem:
   - **Um arquivo**: o `.zip`, o `.cue` ou o `.bin`;
   - **Uma pasta**: a pasta onde estão o `.cue` e o `.bin`.
2. Clique em **Procurar...** e escolha o arquivo ou a pasta. Também dá para **arrastar** o
   arquivo ou a pasta para a janela. Se o jogo estiver em Downloads, na Área de Trabalho ou
   em Documentos com o nome original, ele já aparece escolhido.
3. Confira a mensagem logo abaixo:
   - em **verde**, **"✔ Parece certo"**: pode seguir;
   - em **laranja**, **"Atenção"**: o `.bin` não tem o tamanho da versão europeia e a
     instalação deve recusá-lo ([o meu arquivo serve?](#o-meu-arquivo-do-jogo-serve));
   - em **vermelho**: a mensagem diz o que falta (por exemplo, o `.bin` longe do `.cue`).
4. Clique em **Instalar**. O instalador copia o jogo para a pasta `disc` (o seu arquivo
   original não muda) e monta tudo sozinho. Se faltar o **Python**, ele é instalado: se o
   Windows pedir permissão, clique em **Sim**.
5. Espere a barra chegar ao fim (de 20 a 45 minutos). A etapa mais longa é
   **"[5/7] Compilando o jogo"**, que mostra *parte 812 de 1101* e assim por diante.
   **Mostrar detalhes** mostra tudo o que está acontecendo. Para parar, clique em
   **Cancelar**: depois, abrindo o instalador de novo, ele continua de onde parou.

Terminou quando aparecer **"✅ Instalação concluída!"** em verde: clique em **Jogar**. Se a
instalação parar, a janela mostra as últimas mensagens; veja
[Deu erro, e agora?](#-deu-erro-e-agora).

### Passo 5: jogue! ⚽

Clique duas vezes no atalho **ISS Deluxe Recomp** na **Área de Trabalho** (ou em
`Jogar.bat`, na pasta `iss-deluxe`). Na primeira vez, veja
[Primeira partida](#-primeira-partida).

<details>
<summary>Prefere usar o Git ou o terminal?</summary>

Com o Git, atualizar fica mais fácil (`git pull`). No PowerShell:

```powershell
winget install --id Git.Git -e
```

Feche e abra o PowerShell de novo, e então:

```powershell
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
.\Install.bat
```

Para instalar sem a janela, use o setup direto:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1 -Disc "C:\caminho\do\jogo.zip"
```

`-Disc` aceita o `.zip`, o `.cue`, o `.bin` ou a pasta com o `.cue` e o `.bin`. Sem `-Disc`,
abre uma janela para escolher o arquivo.
</details>

---

## 🐧 Linux

*Testado no CachyOS (Arch). Deve funcionar em Ubuntu, Debian, Mint, Fedora e derivados.*

### Passo 1: baixe o pacote

Clique para baixar: **[iss-deluxe-recomp.zip](https://github.com/issdrecomp/issdrecomp/releases/latest/download/iss-deluxe-recomp.zip)**
(uns 40 MB). Ele vai para a pasta **Downloads**.

### Passo 2: extraia

No gerenciador de arquivos, clique com o **botão direito** em `iss-deluxe-recomp.zip` e
escolha **Extrair aqui** (no Dolphin, do KDE e do CachyOS: **Extrair → Extrair arquivo
aqui**). Aparece a pasta **`iss-deluxe`**. Arraste essa pasta para a sua **pasta pessoal**
(`/home/seunome`).

### Passo 3: abra o instalador

Abra o terminal: aperte **Ctrl + Alt + T**, ou procure **Terminal** no menu de aplicativos
(no KDE e no CachyOS ele se chama **Konsole**). Cole este comando e aperte **Enter**:

```bash
bash ~/iss-deluxe/install.sh
```

> Para **colar** no terminal, use **Ctrl + Shift + V**.

As janelas abrem no idioma do sistema. Para escolher o idioma, rode com `--lang`:
`bash ~/iss-deluxe/install.sh --lang pt` (português), `--lang en` (inglês) ou `--lang es`
(espanhol).

### Passo 4: escolha o jogo e instale

1. Na janela **"Onde está o jogo original?"**, marque **Um arquivo** (o `.zip`, o `.cue` ou
   o `.bin`) ou **Uma pasta** (a pasta com o `.cue` e o `.bin`) e clique em **OK**.
2. Escolha o arquivo ou a pasta. A janela já abre na pasta Downloads.
3. Confira o resumo e clique em **Instalar**. O instalador copia o jogo para a pasta `disc`
   (o seu arquivo original não muda) e monta tudo sozinho.
4. Se faltar algum programa (compilador, cmake, Python...), aparece uma janela pedindo a
   **sua senha**: digite e confirme. O instalador instala o que falta.
5. Espere a barra chegar ao fim (de 20 a 45 minutos). Para parar, clique em **Cancelar**:
   depois, abrindo o instalador de novo, ele continua de onde parou.

Terminou quando aparecer **"✅ Instalação concluída!"**: clique em **Jogar agora**. Se a
instalação parar, aparece uma janela com as últimas mensagens; veja
[Deu erro, e agora?](#-deu-erro-e-agora).

> As janelas usam o **zenity**, que já vem no GNOME, no CachyOS e na maioria dos sistemas.
> Sem ele, no KDE a escolha é feita com o **kdialog** e o progresso aparece num terminal.
> Sem nenhum dos dois, as perguntas aparecem no próprio terminal: arraste o arquivo ou a
> pasta do jogo para a janela e aperte Enter.

### Passo 5: jogue! ⚽

Abra o menu de aplicativos e procure **ISS Deluxe Recomp**. Ou, no terminal:
`~/iss-deluxe/jogar.sh`. Na primeira vez, veja [Primeira partida](#-primeira-partida).

<details>
<summary>Prefere usar o Git ou o terminal?</summary>

Com o Git, atualizar fica mais fácil (`git pull`). Instale o Git com a linha do seu
sistema (`sudo pacman -S --needed git`, `sudo apt install git` ou `sudo dnf install git`)
e depois:

```bash
git clone --recursive https://github.com/issdrecomp/issdrecomp.git ~/iss-deluxe
bash ~/iss-deluxe/install.sh
```

Para instalar sem janelas, use o setup direto: digite `bash ~/iss-deluxe/setup.sh ` (com
um **espaço** no final), **arraste o arquivo ou a pasta do jogo** para o terminal e aperte
**Enter**. No **Konsole**, ao soltar aparece um menu: escolha **Colar localização**.

```bash
bash ~/iss-deluxe/setup.sh '/home/voce/Downloads/International Superstar Soccer Deluxe (Europe).zip'
```

Se faltar algum programa, o setup pergunta **"Quer que eu instale agora?"**: aperte
**Enter** e digite a sua senha. Aparece muito texto e avisos (`warning`): é normal.
</details>

---

## 🍎 Mac

*Ainda não testado no Mac. Se você testar, conte para nós abrindo uma issue.*

### Passo 1: instale as ferramentas da Apple e o Homebrew

Abra o **Terminal** (aperte **Cmd + Espaço**, digite **Terminal** e aperte **Enter**) e
cole o comando abaixo. Abre uma janela da Apple: clique em **Instalar** e espere terminar.
Isso instala o compilador.

```bash
xcode-select --install
```

Depois instale o [Homebrew](https://brew.sh/lang/pt-br/) (uma "loja de programas" para o
terminal). Cole o comando que aparece no site dele e siga as instruções na tela.

### Passo 2: baixe e extraia o pacote

Clique para baixar: **[iss-deluxe-recomp.zip](https://github.com/issdrecomp/issdrecomp/releases/latest/download/iss-deluxe-recomp.zip)**.
Na pasta **Downloads**, clique duas vezes no `.zip` para extrair (o Safari às vezes já
extrai sozinho). Arraste a pasta **`iss-deluxe`** para a sua **pasta pessoal** (a da
casinha, com o seu nome).

### Passo 3: abra o instalador

No Terminal, cole e aperte **Enter**:

```bash
bash ~/iss-deluxe/install.sh
```

As janelas abrem no idioma do Mac. Para escolher: `--lang pt`, `--lang en` ou `--lang es`
no fim do comando.

### Passo 4: escolha o jogo e instale

1. Clique em **Um arquivo** (o `.zip`, o `.cue` ou o `.bin`) ou em **Uma pasta** (a pasta
   com o `.cue` e o `.bin`) e escolha o arquivo ou a pasta.
2. Confira o resumo e clique em **Instalar**. A instalação continua numa janela do
   **Terminal**.
3. Se faltar algum programa, aparece **"Quer que eu instale agora?"**: aperte **Enter**.
4. Espere aparecer **"✅ Instalação concluída!"** (de 20 a 45 minutos).

### Passo 5: jogue! ⚽

No Terminal: `~/iss-deluxe/jogar.sh`.

---

## 🎮 Primeira partida

1. Abre o **launcher** (a tela inicial do jogo).
2. Na página **Mods**, ligue **Tradução PT-BR** para jogar em português. Os outros mods
   estão [explicados abaixo](#mods-incluídos). Todos vêm desligados.
3. Na página **Controls**, configure os controles, se quiser.
4. Clique em **Play**.

Controles de videogame (Xbox, PlayStation, genéricos) funcionam sozinhos. No teclado:

| PlayStation | Teclado | | PlayStation | Teclado |
|---|---|---|---|---|
| Direcional | Setas | | L1 / L2 | Q / Z |
| ✕ | S | | R1 / R2 | E / C |
| ○ | D | | L3 / R3 | T / Y |
| □ | A | | START | Enter |
| △ | W | | SELECT | Shift direito |

---

## ⏱️ O que o instalador faz, passo a passo

A barra do instalador passa por 7 etapas. Rodar de novo (para atualizar, por exemplo) é
bem mais rápido, porque só o que mudou é refeito.

| Etapa | Tempo | O que acontece |
|---|---|---|
| **[1/7]** Conferindo os programas | segundos | Uma linha ✔ para cada programa. Se faltar algo, oferece instalar |
| **[2/7]** Preparando o disco | até 1 min | Copia o jogo para a pasta `disc`: extrai o `.zip` ou copia o `.cue` e o `.bin` (se você escolheu uma pasta, acha os dois nela) |
| **[3/7]** Baixando o framework e conferindo o disco | 1 a 5 min | Baixa as partes do projeto e confere se o jogo é a versão certa |
| **[4/7]** Traduzindo o jogo para código C | 1 a 5 min | Converte o jogo do PlayStation em código de PC |
| **[5/7]** Compilando | 15 a 40 min | **A etapa mais longa.** A barra mostra *parte 812 de 1101*. Nos detalhes aparecem centenas de linhas e avisos: é normal |
| **[6/7]** Extraindo os arquivos para o ModKit | ~1 min | Prepara o editor de times e uniformes |
| **[7/7]** Criando os atalhos | segundos | Atalho no menu (Linux) ou na Área de Trabalho (Windows) |

Pelo terminal (`setup.sh`), no fim aparece um resumo como este (os caminhos mudam conforme
o seu computador):

```
✅ Instalação concluída!

  Para jogar, escolha uma opção:
    • procure "ISS Deluxe Recomp" no menu de aplicativos;
    • ou rode no terminal:  "/home/voce/iss-deluxe/jogar.sh"

  Executável:     /home/voce/iss-deluxe/ISSDeluxeRecomp/build-release/ISSDeluxe_Recompiled
  Memory cards:   /home/voce/iss-deluxe/ISSDeluxeRecomp/saves/
  ModKit:         bash "/home/voce/iss-deluxe/modkit/modkit.sh"
  Registro:       /home/voce/iss-deluxe/setup.log
```

Tudo fica gravado no arquivo **`setup.log`**, na pasta do projeto. No Windows, a janela do
instalador também grava a saída completa (com as mensagens dos compiladores) em
**`installer.log`**.

---

## 🆘 Deu erro, e agora?

Quando a instalação para, o instalador mostra as **últimas mensagens** (no Windows, em
**Mostrar detalhes**): quase sempre elas dizem o que fazer. Corrija e abra o instalador de
novo: ele continua de onde parou.
Abaixo estão os casos mais comuns, com a mensagem que aparece. Use **Ctrl+F** nesta página
para procurar um pedaço da mensagem que você recebeu.

<details>
<summary><b>"Faltam programas: cmake" (ou ninja, Python, compilador)</b></summary>

O instalador instala sozinho: no Linux aparece uma janela pedindo a sua senha; no Windows,
o Windows pede permissão (clique em **Sim**). Se você recusou ou a instalação falhou, a
mensagem mostra o comando para fazer à mão, por exemplo:

```
✘ Faltam programas: cmake.

  Copie e cole este comando no terminal e aperte Enter (ele vai pedir a sua senha):

      sudo pacman -S --needed cmake
```

Cole o comando no terminal, aperte Enter e abra o instalador de novo.
</details>

<details>
<summary><b>"Permissão negada" ao rodar ./install.sh ou ./setup.sh</b></summary>

Use `bash` na frente, que funciona sempre:

```bash
bash ~/iss-deluxe/install.sh
```
</details>

<details>
<summary><b>"Este disco não é a versão aceita"</b></summary>

```
✘ Este disco não é a versão aceita (International Superstar Soccer Deluxe, PAL europeia, SLES-00511).
```

O arquivo não é a versão europeia exata. Pode ser a versão americana ou japonesa (não
funcionam), um `.iso` (formato que perde dados) ou uma cópia com erro de leitura. Veja
[O meu arquivo do jogo serve?](#o-meu-arquivo-do-jogo-serve).
</details>

<details>
<summary><b>"Não achei o disco do jogo"</b></summary>

O instalador não sabe onde está o arquivo. Abra o instalador de novo (`Install.bat` ou
`bash install.sh`) e escolha o arquivo ou a pasta do jogo. Outra opção: copie o arquivo
para a pasta `disc` dentro de `iss-deluxe` e rode o instalador.
</details>

<details>
<summary><b>"Não achei o jogo nesta pasta"</b></summary>

A pasta escolhida não tem `.cue`, `.bin` nem `.zip` (o instalador olha a pasta e as
subpastas logo abaixo dela). Escolha a pasta onde os arquivos do jogo estão de fato, ou
marque **Um arquivo** e escolha o `.zip` ou o `.cue`.
</details>

<details>
<summary><b>"O .bin não está na mesma pasta do .cue" (ou "O .cue cita '...'")</b></summary>

O `.cue` e o `.bin` precisam estar **na mesma pasta**. Junte os dois e escolha de novo. Se
você só renomeou o `.bin`, o instalador corrige sozinho.
</details>

<details>
<summary><b>"O arquivo está compactado em .7z" (ou .rar)</b></summary>

Extraia primeiro: botão direito no arquivo → **Extrair aqui**. Depois escolha a pasta que
saiu (ou o `.cue` de dentro dela). Arquivos `.zip` não precisam ser extraídos.
</details>

<details>
<summary><b>Aviso sobre Vulkan: "SDK headers/glslc not found"</b></summary>

```
-- Vulkan backend: PSX_ENABLE_VULKAN=ON but SDK headers/glslc not found - gpu_vk_renderer.c builds as a software stub
```

**Pode ignorar.** O jogo usa OpenGL. O Vulkan é opcional. Outros avisos que também podem ser
ignorados: `warning: ...`, `ccache not found` e `SDL3 não encontrado. O setup vai baixar
uma cópia`.
</details>

<details>
<summary><b>"Pouco espaço livre"</b></summary>

```
✘ Pouco espaço livre: 2 GB nesta partição. A instalação precisa de uns 4 GB.
```

Esvazie a lixeira, apague downloads antigos e rode de novo. Se a instalação parar no meio
com `No space left on device` (ou `Não há espaço disponível`), libere espaço e rode de novo:
ela continua de onde parou.
</details>

<details>
<summary><b>Pasta com acento ("Área de Trabalho", "Músicas"...)</b></summary>

O **arquivo do jogo** pode estar em pasta com acento ou espaço: funciona (testado no Linux;
no Windows o instalador já ajusta o terminal para acentos). Para a **pasta do projeto**,
prefira `C:\Jogos` no Windows e a sua pasta pessoal no Linux e no Mac (passo 2).
</details>

<details>
<summary><b>"Esta pasta está incompleta: falta o framework"</b></summary>

Você baixou o projeto pelo botão **Code → Download ZIP** do GitHub. Esse ZIP vem
incompleto. Apague a pasta e baixe o pacote do passo 1
([iss-deluxe-recomp.zip](https://github.com/issdrecomp/issdrecomp/releases/latest/download/iss-deluxe-recomp.zip)).
</details>

<details>
<summary><b>Windows: erro de caminho longo ("path too long", "nome de arquivo muito longo")</b></summary>

A pasta do projeto está num caminho comprido demais. Mova a pasta `iss-deluxe` para
`C:\Jogos` (passo 2) e abra o instalador de novo.
</details>

<details>
<summary><b>Windows: "a execução de scripts foi desabilitada neste sistema"</b></summary>

Você rodou `.\setup.ps1` direto. Use o `Install.bat` (passo 3), que libera o script só
desta vez. Pelo terminal, use:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```
</details>

<details>
<summary><b>Windows: clico no Install.bat e nada acontece</b></summary>

Abra o PowerShell, entre na pasta (`cd C:\Jogos\iss-deluxe`) e rode este comando para ver
a mensagem de erro:

```powershell
powershell -ExecutionPolicy Bypass -File installer\installer-windows.ps1
```

Se a janela continuar sem abrir, instale pelo terminal (veja **Prefere o terminal?** no
passo 5, em **Prefere usar o Git ou o terminal?**).
</details>

<details>
<summary><b>Linux: as janelas do instalador não abrem</b></summary>

Falta o **zenity**. Instale com a linha do seu sistema e abra o instalador de novo:

| Sistema | Comando |
|---|---|
| Arch, CachyOS, Manjaro, EndeavourOS | `sudo pacman -S --needed zenity` |
| Ubuntu, Debian, Mint, Pop!_OS | `sudo apt install zenity` |
| Fedora | `sudo dnf install zenity` |

Ou use as perguntas no terminal: `bash ~/iss-deluxe/install.sh --terminal`.
</details>

<details>
<summary><b>Os mods visuais não aparecem</b></summary>

No launcher, troque o renderizador para **OpenGL**.
</details>

<details>
<summary><b>Outro erro</b></summary>

Peça ajuda abrindo uma *issue* no GitHub e **anexe o arquivo `setup.log`** da pasta
`iss-deluxe` (no Windows, anexe também o `installer.log`). Eles têm tudo o que aconteceu
na instalação. Problemas mais técnicos estão em
[docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md#problemas-de-build-menos-comuns).
</details>

---

## 💾 Saves, atualizar e desinstalar

**Onde ficam os saves:** na pasta `iss-deluxe/ISSDeluxeRecomp/saves/` (arquivos `card1.mcd`
e `card2.mcd`). A pasta aparece na primeira vez que o jogo salva. Copie essa pasta para
outro lugar se quiser guardar os seus campeonatos.

**Como atualizar:** baixe o pacote novo
([iss-deluxe-recomp.zip](https://github.com/issdrecomp/issdrecomp/releases/latest/download/iss-deluxe-recomp.zip))
e extraia **no mesmo lugar de antes** (`C:\Jogos` no Windows; a pasta pessoal no Linux e no
Mac), **substituindo** os arquivos quando o sistema perguntar. Depois abra o instalador: ele
já sugere o jogo que está na pasta `disc` (no Linux e no Mac, clique em **Usar este**) e
clique em **Instalar**. Ele só refaz o que mudou (de 1 a 5 minutos, ou mais se o código do
jogo mudou). Os saves, o disco e os mods são mantidos, porque o pacote não traz essas pastas.

Se você instalou com o Git: `git pull` na pasta `iss-deluxe` e abra o instalador.

**Como desinstalar:**

1. Se quiser guardar os saves, copie a pasta `ISSDeluxeRecomp/saves/` para outro lugar.
2. Apague a pasta `iss-deluxe`.
3. Apague o atalho:
   - **Windows:** o atalho **ISS Deluxe Recomp** da Área de Trabalho;
   - **Linux:** rode `rm ~/.local/share/applications/iss-deluxe-recomp.desktop`.
4. Opcional, no Windows: apague a pasta `%LOCALAPPDATA%\retcomm\toolchains` (cole esse
   endereço na barra do Explorador de Arquivos). São as ferramentas de compilação baixadas
   pelo instalador.

---

## O meu arquivo do jogo serve?

Um CD de PlayStation vira arquivo de computador como um par:

- **`.bin`**: o conteúdo do CD inteiro (uns 270 MB);
- **`.cue`**: um arquivo de texto pequeno que funciona como índice do `.bin`.

Muitas vezes os dois vêm dentro de um **`.zip`**. Só serve a **versão europeia (PAL),
código SLES-00511**, porque o jogo é convertido instrução por instrução e todos os mods
foram feitos para essa versão. O nome do arquivo costuma ser **"International Superstar
Soccer Deluxe (Europe)"**, e o `.bin` tem exatamente **282.240.000 bytes**. O instalador
confere sozinho em menos de 1 segundo.

| O que você tem | O que fazer |
|---|---|
| `.zip` com `.bin` e `.cue` | Use o `.zip` direto, sem extrair |
| `.bin` + `.cue` | No instalador, marque **Uma pasta** e escolha a pasta onde estão os dois |
| Só o `.bin` | Use o `.bin`: o instalador cria o `.cue` |
| `.7z` ou `.rar` | Extraia primeiro (botão direito → Extrair aqui) |
| `.chd` | Converta: `chdman extractcd -i ISS.chd -o ISS.cue -ob ISS.bin` (o `chdman` vem com o MAME; no Arch: `sudo pacman -S mame-tools`) |
| `.ecm` | Converta com o `unecm` para obter o `.bin` |
| `.iso` ou `.pbp` | Não serve. Faça a imagem de novo a partir do CD |
| Versão americana ou japonesa | Não serve. É preciso a europeia |
| O CD original | Faça a imagem (abaixo) |

<details>
<summary><b>Como fazer a imagem a partir do seu CD</b></summary>

Você precisa de um leitor de CD/DVD e de um programa que grave em modo **raw (2352 bytes
por setor)**, no formato `.bin` + `.cue`:

- **Windows:** [ImgBurn](https://www.imgburn.com/), opção *Create image file from disc*, ou
  [DiscImageCreator](https://github.com/saramibreak/DiscImageCreator):
  `DiscImageCreator.exe cd <letra do leitor> ISS.bin 8`
- **Linux:** `cdrdao read-cd --read-raw --datafile ISS.bin --device /dev/sr0 ISS.toc`
  e depois `toc2cue ISS.toc ISS.cue`
</details>

<details>
<summary><b>Dados técnicos do arquivo aceito (para conferir à mão)</b></summary>

| Campo | Valor |
|---|---|
| Título | International Superstar Soccer Deluxe (Europe) |
| Serial | SLES-00511 (PAL) |
| Trilhas | 1 trilha de dados (MODE2/2352) |
| Tamanho do `.bin` | 282.240.000 bytes |
| MD5 | `952cd219e13ca39dba4097d5249590d6` |
| SHA-1 | `ffadb47cb54bb626caeac0fdfbc1f5bfcfb56b0d` |
| CRC32 | `135fc3d2` |

Para calcular o MD5: `md5sum arquivo.bin` (Linux), `md5 arquivo.bin` (Mac) ou
`Get-FileHash -Algorithm MD5 arquivo.bin` (PowerShell).

`.cue` de referência:

```
FILE "International Superstar Soccer Deluxe (Europe).bin" BINARY
  TRACK 01 MODE2/2352
    INDEX 01 00:00:00
```
</details>

---

## Mods incluídos

Ligue e desligue na página **Mods** do launcher. Todos funcionam juntos. Os visuais precisam
do renderizador OpenGL.

| Mod | O que faz |
|---|---|
| **Tradução PT-BR** | Menus, mensagens, treinos e cenários em português (a narração continua em inglês, e a fonte do jogo não tem acentos) |
| **Widescreen** | Tela larga (16:9, 21:9 ou do tamanho da janela) sem esticar: mais campo nas laterais |
| **Câmera afastada** | Mostra mais campo durante a partida (1,33x ou 2x) |
| **Filtros CRT** | Sete imitações de TV de tubo: scanlines, curvatura, sinal composto |
| **Modo 2.5D** | Profundidade no estilo HD-2D: foco, luz, sombras, névoa e brilho |
| **Aprimoramento de jogo** | Imagem a 100, 120, 144 ou 240 fps e carregamentos mais curtos |
| **HUD personalizado** | Placar montado por você no ModKit |
| **Times novos** | Seleções criadas no ModKit. Na escolha de times, aperte SELECT sobre uma bandeira |

Câmera, CRT, 2.5D e HUD mudam com o jogo aberto. Tradução, widescreen e fps valem a partir
do próximo início. Detalhes técnicos em [ISSDeluxeRecomp/mods/README.md](ISSDeluxeRecomp/mods/README.md).

## ISS ModKit

Editor de times, jogadores, uniformes, estádios, imagens, textos, áudio e placar, que abre
no navegador. Tudo fica no seu computador.

- **Windows:** clique duas vezes em `modkit\ModKit.bat`, na pasta `iss-deluxe`.
- **Linux e Mac:** no terminal, na pasta `iss-deluxe`: `bash modkit/modkit.sh`.

Quando terminar um mod, clique em **Aplicar no jogo**. O disco original nunca é alterado.
Detalhes em [modkit/README.md](modkit/README.md).

---

## Para desenvolvedores

Como o port funciona, a estrutura das pastas e os comandos de compilação estão em
[docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md).

## Legal e licenças

- Este projeto **não contém** nenhum dado, código ou imagem do jogo original. Para usar,
  você precisa ter uma cópia legítima de *International Superstar Soccer Deluxe* e fazer
  o dump do seu próprio disco.
- *International Superstar Soccer* é marca da Konami. Este projeto não tem ligação com a
  Konami nem é endossado por ela.
- Não distribua o conteúdo de `generated/`, `build-release/`, `disc/` ou `modkit_data/`.
  Eles contêm material derivado do jogo.
- [psxrecomp](https://github.com/mstan/psxrecomp): **PolyForm Noncommercial 1.0.0**.
  Uso comercial não é permitido.
- [recomp-ui](https://github.com/RetroPortingToolKit/recomp-ui): veja `ISSDeluxeRecomp/recomp-ui/LICENSE`.
- OpenBIOS e bibliotecas de terceiros: veja `ISSDeluxeRecomp/psxrecomp/THIRD_PARTY_ATTRIBUTION.md`.
