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

- ✅ **O arquivo do jogo**: um `.zip`, ou um par `.bin` + `.cue`, da **versão europeia**
  (código **SLES-00511**). [Como saber se o meu serve?](#o-meu-arquivo-do-jogo-serve)
- ✅ **4 GB livres** no computador
- ✅ **Internet** durante a instalação
- ✅ **De 20 a 45 minutos** (23 min num PC de 8 núcleos). Quase todo o tempo é só esperar.

Agora escolha o seu sistema e siga os passos **na ordem**:

| [🪟 **Windows**](#-windows) | [🐧 **Linux**](#-linux) | [🍎 **Mac**](#-mac) |
|:---:|:---:|:---:|

---

## 🪟 Windows

*Windows 10 ou 11.*

### Passo 1: abra o PowerShell

Aperte a tecla **Windows** do teclado, digite **PowerShell** e aperte **Enter**. Abre uma
janela azul ou preta onde você digita comandos.

> Para **colar** um comando nessa janela, clique com o **botão direito** do mouse. Depois
> aperte **Enter** para rodar.

### Passo 2: instale o Git

O Git é o programa que baixa o projeto. Cole este comando e aperte Enter:

```powershell
winget install --id Git.Git -e
```

Se aparecer uma pergunta, digite `S` (ou `Y`) e aperte Enter. Quando terminar, **feche o
PowerShell e abra de novo** (passo 1).

### Passo 3: baixe o projeto

Cole os dois comandos, um de cada vez:

```powershell
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
```

Isso cria a pasta **`iss-deluxe`** dentro da sua pasta de usuário (`C:\Users\SeuNome`).

### Passo 4: instale o jogo

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```

1. Se faltar o **Python**, o instalador pergunta **"Quer que eu instale agora?"**. Aperte
   **Enter** para aceitar.
2. Abre uma janela para **escolher o arquivo do jogo**. Escolha o `.zip`, o `.cue` ou o
   `.bin`.
3. Espere. Aparece muito texto, inclusive avisos (`warning`), **e isso é normal**. Não
   feche a janela.

Terminou quando aparecer **"Instalação concluída!"** em verde. Se aparecer uma mensagem em
vermelho, veja [Deu erro, e agora?](#-deu-erro-e-agora).

### Passo 5: jogue! ⚽

Clique duas vezes no atalho **ISS Deluxe Recomp** na **Área de Trabalho**. Na primeira vez,
veja [Primeira partida](#-primeira-partida).

---

## 🐧 Linux

*Testado no CachyOS (Arch). Deve funcionar em Ubuntu, Debian, Mint, Fedora e derivados.*

### Passo 1: abra o terminal

Aperte **Ctrl + Alt + T**, ou procure **Terminal** no menu de aplicativos (no KDE e no
CachyOS ele se chama **Konsole**).

> Para **colar** no terminal, use **Ctrl + Shift + V**. Quando pedir a **senha**, digite a
> senha do seu usuário e aperte Enter. É normal **não aparecer nada** enquanto você digita.

### Passo 2: instale o Git

Cole a linha do seu sistema:

| Sistema | Comando |
|---|---|
| Arch, CachyOS, Manjaro, EndeavourOS | `sudo pacman -S --needed git` |
| Ubuntu, Debian, Mint, Pop!_OS | `sudo apt install git` |
| Fedora | `sudo dnf install git` |

Os outros programas necessários são oferecidos pelo próprio instalador no passo 4.

### Passo 3: baixe o projeto

```bash
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
```

Isso cria a pasta **`iss-deluxe`** dentro da sua pasta pessoal.

### Passo 4: instale o jogo

Digite `bash setup.sh ` (com um **espaço** no final), **arraste o arquivo do jogo** para a
janela do terminal (o caminho aparece sozinho) e aperte **Enter**. No **Konsole** (KDE,
CachyOS), ao soltar o arquivo aparece um menu: escolha **Colar localização**. Fica parecido
com isto:

```bash
bash setup.sh '/home/voce/Downloads/International Superstar Soccer Deluxe (Europe).zip'
```

1. Se faltar algum programa, o instalador mostra a lista e pergunta **"Quer que eu instale
   agora?"**. Aperte **Enter** para aceitar e digite a sua senha.
2. Espere. Aparece muito texto, inclusive avisos (`warning`), **e isso é normal**.

Terminou quando aparecer **"✅ Instalação concluída!"**. Se aparecer **✘** em vermelho, veja
[Deu erro, e agora?](#-deu-erro-e-agora).

### Passo 5: jogue! ⚽

Abra o menu de aplicativos e procure **ISS Deluxe Recomp**. Ou, no terminal, dentro da
pasta `iss-deluxe`: `./jogar.sh`. Na primeira vez, veja [Primeira partida](#-primeira-partida).

---

## 🍎 Mac

*Ainda não testado no Mac. Se você testar, conte para nós abrindo uma issue.*

### Passo 1: abra o Terminal

Aperte **Cmd + Espaço**, digite **Terminal** e aperte **Enter**.

### Passo 2: instale as ferramentas da Apple e o Homebrew

Cole o comando abaixo. Abre uma janela da Apple: clique em **Instalar** e espere terminar.
Isso instala o compilador e o Git.

```bash
xcode-select --install
```

Depois instale o [Homebrew](https://brew.sh/lang/pt-br/) (uma "loja de programas" para o
terminal). Cole o comando que aparece no site dele e siga as instruções na tela.

### Passo 3: baixe o projeto

```bash
git clone --recursive https://github.com/issdrecomp/issdrecomp.git iss-deluxe
cd iss-deluxe
```

### Passo 4: instale o jogo

Digite `bash setup.sh ` (com um **espaço** no final), **arraste o arquivo do jogo** para a
janela do Terminal e aperte **Enter**. Se faltar algum programa, o instalador pergunta
**"Quer que eu instale agora?"**: aperte **Enter** para aceitar. Espere aparecer
**"✅ Instalação concluída!"**.

### Passo 5: jogue! ⚽

No Terminal, dentro da pasta `iss-deluxe`: `./jogar.sh`.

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

O instalador mostra 7 etapas. Rodar de novo (para atualizar, por exemplo) é bem mais
rápido, porque só o que mudou é refeito.

| Etapa | Tempo | O que acontece |
|---|---|---|
| **[1/7]** Conferindo os programas | segundos | Uma linha ✔ para cada programa. Se faltar algo, oferece instalar |
| **[2/7]** Preparando o disco | até 1 min | Extrai o `.zip` (ou copia o `.bin`/`.cue`) para a pasta `disc` |
| **[3/7]** Baixando o framework e conferindo o disco | 1 a 5 min | Baixa as partes do projeto e confere se o jogo é a versão certa |
| **[4/7]** Traduzindo o jogo para código C | 1 a 5 min | Converte o jogo do PlayStation em código de PC |
| **[5/7]** Compilando | 15 a 40 min | **A etapa mais longa.** Centenas de linhas e avisos: é normal. `[812/1362]` mostra o progresso |
| **[6/7]** Extraindo os arquivos para o ModKit | ~1 min | Prepara o editor de times e uniformes |
| **[7/7]** Criando os atalhos | segundos | Atalho no menu (Linux) ou na Área de Trabalho (Windows) |

No fim aparece um resumo como este (os caminhos mudam conforme o seu computador):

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

Tudo o que aparece na tela fica gravado no arquivo **`setup.log`**, na pasta do projeto.

---

## 🆘 Deu erro, e agora?

Leia as **últimas linhas** que o instalador mostrou: quase sempre elas dizem o que fazer.
Abaixo estão os casos mais comuns, com a mensagem que aparece. Use **Ctrl+F** nesta página
para procurar um pedaço da mensagem que você recebeu.

<details>
<summary><b>"Faltam programas: cmake" (ou ninja, Python, compilador)</b></summary>

O instalador já oferece instalar: responda **S** (ou só aperte Enter) e digite a sua senha.
Se você respondeu "n" ou a instalação falhou, ele mostra o comando para fazer à mão, por
exemplo:

```
✘ Faltam programas: cmake.

  Copie e cole este comando no terminal e aperte Enter (ele vai pedir a sua senha):

      sudo pacman -S --needed cmake
```

Cole o comando, aperte Enter e rode `bash setup.sh` de novo. No Windows, depois de instalar
o Python, **feche e abra o PowerShell** antes de rodar o setup outra vez.
</details>

<details>
<summary><b>"Permissão negada" ao rodar ./setup.sh</b></summary>

Use `bash` na frente, que funciona sempre:

```bash
bash setup.sh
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

O instalador não sabe onde está o arquivo. Rode de novo **arrastando o arquivo** para o
terminal depois de `bash setup.sh `, ou copie o arquivo para a pasta `disc` dentro de
`iss-deluxe` e rode `bash setup.sh`.
</details>

<details>
<summary><b>"O .cue cita '...', mas esse arquivo não está na mesma pasta"</b></summary>

O `.cue` e o `.bin` precisam estar **na mesma pasta**. Junte os dois e rode de novo. Se você
só renomeou o `.bin`, o instalador corrige sozinho.
</details>

<details>
<summary><b>"O arquivo está compactado em .7z" (ou .rar)</b></summary>

Extraia primeiro: botão direito no arquivo → **Extrair aqui**. Depois use o `.cue` ou o
`.bin` que saiu de dentro. Arquivos `.zip` não precisam ser extraídos.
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
prefira o lugar padrão, que é onde o passo 3 cria a pasta `iss-deluxe`.
</details>

<details>
<summary><b>"Esta pasta não veio do 'git clone'"</b></summary>

Você baixou o projeto pelo botão **Code → Download ZIP** do GitHub. Esse ZIP vem
incompleto. Apague a pasta e baixe com o comando do passo 3.
</details>

<details>
<summary><b>Windows: "a execução de scripts foi desabilitada neste sistema"</b></summary>

Você rodou `.\setup.ps1` direto. Use o comando do passo 4, que libera o script só desta vez:

```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
```
</details>

<details>
<summary><b>Os mods visuais não aparecem</b></summary>

No launcher, troque o renderizador para **OpenGL**.
</details>

<details>
<summary><b>Outro erro</b></summary>

Peça ajuda abrindo uma *issue* no GitHub e **anexe o arquivo `setup.log`** da pasta
`iss-deluxe`. Ele tem tudo o que apareceu na tela. Problemas mais técnicos estão em
[docs/DESENVOLVIMENTO.md](docs/DESENVOLVIMENTO.md#problemas-de-build-menos-comuns).
</details>

---

## 💾 Saves, atualizar e desinstalar

**Onde ficam os saves:** na pasta `iss-deluxe/ISSDeluxeRecomp/saves/` (arquivos `card1.mcd`
e `card2.mcd`). A pasta aparece na primeira vez que o jogo salva. Copie essa pasta para
outro lugar se quiser guardar os seus campeonatos.

**Como atualizar:** abra o terminal (ou PowerShell) na pasta `iss-deluxe` e rode:

```bash
git pull
bash setup.sh                                          # Linux e Mac
```

```powershell
git pull
powershell -ExecutionPolicy Bypass -File setup.ps1     # Windows
```

O instalador reaproveita o jogo que já está na pasta `disc` e só refaz o que mudou (cerca
de 1 a 2 minutos). Os saves e os mods são mantidos.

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
| `.bin` + `.cue` | Use o `.cue` (deixe os dois na mesma pasta) |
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
