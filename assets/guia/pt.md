# Guia do Jayth

Este guia descreve a versão instalada do Jayth: o que cada parte faz, onde fica e como se usa. Os nomes de
botões e menus são os que aparecem na interface (neste idioma). Os dados deste computador (versão, modelo ativo,
pastas, atalhos…) são adicionados à parte, obtidos do próprio app no momento da consulta.

## O que é o Jayth

O Jayth é um aplicativo de desktop para Windows, macOS e Linux que transforma um modelo de IA local (formato GGUF,
com llama.cpp) em um agente que trabalha no computador do usuário: programa, cria e edita arquivos, executa comandos,
usa outros programas, navega na web com seu próprio navegador e lê e cria documentos do Word, Excel, PowerPoint e
PDF. Tudo acontece no computador e funciona sem internet depois que o modelo é baixado. O usuário aprova cada ação
(ou dá carta branca no modo automático). Também é possível usar modelos por API (OpenAI, Claude, Gemini, Ollama…).
Criado por Ing. Jeison Tuiran. Software livre com licença GPL-3.0. Site: https://github.com/Json-Tuiran/jayth.ai

## A janela principal

- **Barra lateral (esquerda):** no topo, o botão ≡ para ocultá-la (Ctrl+Shift+S) e o seletor **Chat / Code**.
  Abaixo, **Nova conversa** (Ctrl+N), **Pesquisar nas suas conversas** (Ctrl+K) e o histórico agrupado por data
  (Hoje, Ontem, Últimos 7 dias…; clique em um grupo para recolhê-lo). Clique com o botão direito em uma conversa:
  **Renomear** ou **Excluir**. Lá embaixo, o botão do seu perfil (**Seu perfil e configurações**) e, quando há uma
  versão nova, o botão de atualização. Com a barra oculta, ela aparece ao passar o mouse pela borda esquerda.
- **Barra superior:** à esquerda, o estado do modelo (ex.: “● Pronto · local”). À direita: **Temporário**
  (chat temporário), o globo (**Navegador do Jayth**), **Layout dos painéis**, a pasta (abre a pasta de
  trabalho), **Configurações** (Ctrl+,) e **⋯ Mais opções** (Pesquisar nesta conversa, Renomear conversa, Abrir pasta de
  trabalho, Excluir conversa). No Jayth Code aparecem também os botões do **Explorador de arquivos** (Ctrl+B), do
  **Terminal** (Ctrl+`) e do **Painel do agente** (Ctrl+L).
- **Menu do seu perfil** (embaixo na barra lateral): Configurações, Personalização, Memória, Assistentes e habilidades,
  Tarefas agendadas, Modelos, Modelos por API…, Atalhos de teclado, Enviar feedback…, Relatar um erro…,
  Apoiar o Jayth, Verificar atualizações, Sobre o Jayth e Sair.
- **Bandeja do sistema:** Mostrar, Pergunta rápida, Parar agente e Sair.

## A caixa de mensagem

- **Enter** envia; **Shift+Enter** insere uma quebra de linha. Ctrl+V cola uma imagem.
- Botão **+**: Anexar arquivos ou documentos…, Anexar imagem…, Anexar captura de tela e **Usar um assistente**.
  São lidos Word, Excel, PowerPoint, PDF (também escaneados), LibreOffice, EPUB, RTF, e-mails salvos (.eml), texto e código; se um documento não
  couber inteiro, o agente continua lendo por partes.
- **Microfone:** ditar com a voz (a transcrição é feita no computador; o modelo de ditado é baixado na primeira vez).
- **Chip de permissões** (ex.: “Perguntar” ou “Automático”): muda o modo de permissão desta conversa.
- **Chip do modelo** (ex.: “Qwen3.8 27B · Baixo”): troca de modelo, o **Esforço** (quanto ele raciocina antes de
  responder: Baixo, Médio, Alto e, nos modelos que oferecem, Máximo), baixa ou adiciona modelos, Gerenciar modelos…,
  Modelos por API… e **Motor** (ligar ou desligar o modelo).
- O **Esforço** faz o que cada modelo permite de fábrica, e o próprio menu explica-o. Modelos locais: os que trazem níveis
  próprios (gpt-oss) usam-nos tal como estão; nos que só ligam ou desligam o raciocínio (Qwen, Gemma, GLM…), «Baixo»
  desliga-o e «Médio» e «Alto» deixam-no pensar até um limite que cresce com o tamanho do modelo (um 2B pensa pouco; um
  de centenas de milhares de milhões de parâmetros não tem limite em «Alto»), e o menu diz quanto demoraria no seu
  computador. Por API: cada serviço recebe-o pelo seu ajuste próprio (Claude, OpenAI, Gemini, OpenRouter, DeepSeek,
  Kimi, GLM, Qwen…) e o seu raciocínio vê-se no chat; se um serviço não o mostra, os números de cada passo dizem quanto
  pensou, e se não deixa escolher o esforço, o Jayth pede-o ao modelo nas suas instruções.
- Se o modelo estiver desligado, acima da caixa aparece um aviso com **Ligar modelo** (pode ser fechado com o ×; ele
  volta se a situação mudar). Se você escrever com o modelo desligado, o Jayth o liga e envia a mensagem quando estiver
  pronto.
- Enquanto o agente trabalha, o botão de enviar vira **Parar**. Se ele estiver pensando e você não quiser esperar mais,
  **Responda já** corta o raciocínio e ele responde com o que já tem.

## Modos de permissão

São alterados no chip de permissões da caixa de mensagem (para essa conversa) ou em **Configurações › Agente e
permissões › Permissões padrão**. São cinco: Somente leitura, Planejar, Perguntar, Editar arquivos e Automático (a
lista exata com a descrição de cada um vem nos dados desta versão). Nos modos que perguntam, cada ação mostra
**Permitir** e **Negar** e, conforme o tipo de ação, **Sempre nesta conversa** e **Sempre permitir** (o que foi
permitido para sempre aparece, e pode ser esquecido, em **Configurações › Agente e permissões › Permissões que você
deu para sempre**). As ações delicadas (excluir, instalar, fechar programas, abrir programas baixados ou com argumentos,
enviar arquivos a outros computadores ou entrar nas pastas compartilhadas deles, scripts que usam a rede, agir numa
conta) pedem permissão também no Automático até você dizer “sempre”; o que é grave (formatar, `sudo`, o registro, pastas
do sistema, os dados privados do Jayth, números de cartão) é confirmado toda vez. Se ninguém responder a uma permissão
no tempo de **Se você não responder a uma permissão** (10 minutos por padrão), essa ação não é feita, e o agente segue
com o resto e conta no final; com uma pergunta, espera o mesmo tempo, segue com o que não depende da sua resposta e
pergunta de novo no final. No **Planejar** o agente pesquisa e propõe um plano; com **Executar o plano** ele o coloca
em prática (ou **Continuar ajustando**). Para parar na hora o controle do mouse: levar o ponteiro ao canto superior
esquerdo da tela.

O que o agente lê em páginas web ou serviços conectados chega marcado como dados, não como ordens; se tiver texto que
tenta lhe dar ordens («ignore suas instruções…»), o Jayth avisa e, até o fim dessa resposta, tudo o que muda algo pede
permissão mesmo no Automático.

## O que aparece enquanto ele trabalha

- Antes de cada ação o agente diz em uma frase o que vai fazer. Cada ação é uma linha com seu ícone e uma
  animação enquanto é executada; ao clicar nela, o detalhe se expande (o comando exato, a alteração, o resultado).
- **Pensamento:** a linha “Pensou por…” se expande para mostrar o raciocínio.
- **Capturas:** quando ele verifica algo olhando a tela ou uma janela, a captura aparece no chat (clique para vê-la
  em tamanho grande).
- **Plano:** em tarefas longas, uma lista de tarefas fixa acima da caixa de mensagem (Plano · n de m).
- **Se ele travar:** as tarefas longas não têm um limite de passos que atrapalhe; se o agente deixar de avançar (repete
  ações ou elas falham várias vezes), o Jayth o interrompe e ele conta em que ponto está.
- **Perguntas:** se precisar de uma informação, ele pergunta com opções; responde-se com um clique ou com **Outra
  resposta…**.
- Os arquivos que o agente cria ou altera podem ser abertos a partir do chat (caminhos como links) e os comandos que o
  usuário deve executar aparecem com os botões **Copiar** e **Executar**.

## Ações sobre as respostas

Abaixo de cada resposta: **Copiar resposta**, **Ler em voz alta**, **Gerar resposta novamente** e **Relatar um problema com esta resposta**; à direita, os tokens que ele escreveu e a
velocidade. Se a resposta alterou arquivos, aparece abaixo o cartão **Alterou 2 arquivos** com cada arquivo, as linhas adicionadas
e removidas e uma nota (“novo”, “para a Lixeira”, “movido para …”): um clique abre o arquivo e o botão dele o volta a como estava
antes dessa resposta; com dois ou mais, **Desfazer tudo**. Cada ação que altera arquivos também tem seu próprio botão para
desfazer só essa alteração. (O que ele moveu volta ao lugar.) **Gerar resposta novamente** pede outra sem perder a
anterior: com “‹ 1/2 ›” você passa de uma para outra, e a conversa segue a partir da que ficar à vista. Quando o agente
usou ferramentas, a linha “Trabalhou por 3 min 12 s” separa o que ele fez da resposta.

Nas respostas longas, aparecem pontos de escuta entre as ações: uma linha que fecha a parte, com dois botões, ouvir (lê só o que o agente contou desde o ponto anterior; ao passar o mouse, mostra a duração aproximada) e copiar essa parte. As partes são cortadas quando o plano muda de tarefa, nas esperas (uma pergunta, uma permissão, uma mensagem sua ou um bom tempo trabalhando) ou ao juntar ~1 min de texto; frases curtas se juntam à seguinte e a resposta final usa o seu próprio **Ler em voz alta**.

## Enquanto trabalha: escrever para ele, permissões e avisos

- **Escrever sem pará-lo:** enquanto ele trabalha, dá para escrever e enviar (Enter ou o botão de enviar que aparece ao
  lado de **Parar**). A mensagem fica na fila acima da caixa de texto (com × para tirá-la) e o agente a vê no próximo
  passo; no chat ela aparece com a nota “Você escreveu isto enquanto ele trabalhava; ele viu aqui”. Se ele for parado antes, o texto volta para a caixa.
- **Passos agrupados:** o que ele pensa entre as ações (“Pensou por um momento”) fica dentro do grupo de ações; ao terminar, o grupo
  se recolhe em uma linha que se abre com um clique. No topo, o status mostra há quanto tempo ele está trabalhando
  (“Trabalhando · local · 1:12”).
- **Permissões:** além de **Permitir** e **Negar**, o campo “Ou diga o que fazer em vez disso e pressione Enter…” nega a ação e passa a instrução ao agente; abaixo
  da ação fica “Você pediu: “…””. **Sempre nesta conversa** não pergunta de novo por esse tipo de ação na conversa;
  **Sempre permitir**, em nenhuma (não é oferecido no que é grave nem nas contas conectadas, e excluir com comandos,
  Git que não se desfaz, tarefas agendadas e pastas do sistema só são lembrados na conversa). Se você não responder a
  tempo, abaixo da ação fica “Sem resposta a tempo: não foi feito…”.
- **Plano:** ao clicar em **Executar o plano**, o chat mostra a marca “Você aprovou o plano: ele é executado passo a passo”.
- **Controle do computador:** enquanto ele usa o mouse e o teclado, um aviso no topo da tela tem **Pausar** (o agente
  espera e o usuário pode usar o mouse; depois, **Continuar**) e **Parar**. Se o agente for clicar onde está o aviso, o
  aviso sai da frente. Também para levando o ponteiro ao canto superior esquerdo.
- **Avisos fora da janela:** se ele espera uma permissão ou uma resposta com o Jayth em segundo plano, o ícone da barra
  de tarefas pisca e aparece um aviso; se uma tarefa de mais de 15 segundos termina enquanto o usuário olha outra coisa,
  ele também avisa (clicar no aviso abre essa conversa).

## Memória da conversa (contexto)

Ao lado do microfone da caixa de mensagem, um anel mostra quanto da memória do modelo a conversa ocupa: na cor de
destaque se há espaço, âmbar a partir de 70 % (com a porcentagem) e vermelho a partir de 85 %. Aos 70 % o Jayth recorta
as saídas antigas das ferramentas (mantém o começo; as três últimas ficam inteiras). Se não bastar, aos 85 % o modelo
resume a parte antiga: o que veio antes da última mensagem do usuário ou, em uma única tarefa muito longa, os primeiros
passos (os últimos ficam como estão). O tamanho do resumo se adapta à memória do modelo. Ao clicar no anel: quanto
ocupa, o que o Jayth vai fazer, **Resumir agora** e **Começar uma conversa nova**. O aviso deixado pelo resumo tem **Ver o resumo**. Em
computadores sem placa de vídeo, resumir pode levar alguns minutos.

## Ações sobre as suas mensagens

Ao passar o mouse sobre uma mensagem sua: **Copiar mensagem**, **Editar e reenviar** (a edição é feita na própria
mensagem; Ctrl+Enter envia, Esc cancela), **Tentar novamente a partir daqui** e **⋯ Mais ações**: **Voltar a este
ponto** (remove essa mensagem e o que veio depois e deixa o texto na caixa) e **Nova conversa a partir daqui** (copia
a conversa até esse ponto; a original não muda). Se depois dessa mensagem o agente alterou arquivos, o Jayth pergunta
se deve **Desfazer essas alterações** ou **Manter os arquivos**. Não é possível voltar a uma mensagem que já ficou
dentro do resumo de uma conversa muito longa. É preciso esperar o agente terminar (ou pará-lo).

## Conversas

- São salvas sozinhas no histórico. **Pesquisar nas suas conversas** (Ctrl+K) pesquisa em títulos e mensagens.
- **Pesquisar nesta conversa** (Ctrl+F) destaca o que você procura e pula de um resultado a outro; no Jayth Code
  pesquisa no arquivo aberto.
- O título é definido pelo modelo após a primeira resposta; muda-se com **Renomear**.
- **Chat temporário** (botão **Temporário** da barra superior): não é salvo no histórico e não usa nem altera a
  memória.
- Os erros do chat (ex.: “Não consigo conectar ao modelo”) trazem **Tentar novamente** e **Remover este aviso**.
- Exportar todas para Markdown ou apagá-las: **Configurações › Dados e privacidade**.
- Quando uma conversa fica muito longa, o Jayth resume a parte antiga para que o modelo não a esqueça.

## Jayth Code (projetos)

- Entra-se com **Code** na barra lateral (Ctrl+2; Ctrl+1 volta ao Chat). **Novo projeto** ou **Abrir pasta…**.
  Os projetos aparecem na seção **Projetos** da barra lateral, cada um com suas conversas (clique com o botão direito:
  **Editar projeto…** para o nome, a pasta e as **instruções do projeto**; **Remover da lista**).
- **Explorador de arquivos** (Ctrl+B): ícones por tipo; os arquivos que o agente alterou têm um ponto verde. Clique
  com o botão direito: Abrir, Abrir com o app padrão, Novo arquivo…, Nova pasta…, Renomear, Copiar caminho, Copiar
  caminho relativo, Mover para a Lixeira. **Ir para um arquivo…** com Ctrl+P.
- **Editor:** abas (Ctrl+S salva, Ctrl+W fecha). Markdown, HTML, SVG e CSV abrem em **Visualização** e é preciso
  mudar para **Código** para editar. Word, Excel, PowerPoint e PDF aparecem em modo de leitura; as imagens, com zoom;
  o áudio e o vídeo (MP4, MOV, MKV, WebM, MP3, WAV, M4A, FLAC, OGG…), com o seu reprodutor (não toca até você clicar
  em reproduzir; barra de espaço, ←/→ para pular 5 s e M para silenciar).
  Cada arquivo é salvo com a codificação e as quebras de linha que já tinha. **Abrir com o app padrão** abre o arquivo
  com o app do sistema. **Quebrar linhas** (Alt+Z) para as linhas longas.
- **Salvar automaticamente (salvamento automático):** por padrão salva após 1 segundo sem digitar. Muda-se em
  **Configurações › Geral › Editor do Jayth Code** (também ao trocar de aba ou de janela, ou desativado: salvar com
  Ctrl+S). Uma aba com “●” tem alterações não salvas; com “⚠”, não foi possível salvar (o motivo aparece ao passar o
  mouse).
- **Alterações do projeto:** se a pasta usa Git, o botão das alterações não salvas mostra quais arquivos mudaram e as
  diferenças; com uma frase e **Salvar versão** elas ficam salvas no Git, no seu computador (nada é enviado).
- **Terminal** (Ctrl+`): o do sistema (PowerShell no Windows, zsh/bash no macOS e no Linux), dentro da pasta do
  projeto; ↑ ↓ percorre o histórico. Para comandos, não para programas interativos.
- **Painel do agente** (Ctrl+L): o chat do projeto; o agente trabalha dentro da pasta do projeto e lê as
  regras de AGENTS.md, JAYTH.md ou CLAUDE.md, se existirem.
- **Layout dos painéis** (barra superior): mostrar ou ocultar painéis, agente à esquerda ou à direita,
  terminal abaixo ou à direita do editor e **Modo foco (só o editor)** (Ctrl+Shift+M). Os divisores podem ser
  arrastados; clique duplo em um deles recolhe o painel ao lado. Tudo é lembrado.

## Navegador do Jayth

Botão do globo na barra superior. O usuário pode navegar nele ou pedir ao agente que use um site (pesquisar dentro
de um site, preencher formulários, páginas com JavaScript). O agente o controla à vista, com seu próprio ponteiro e um
brilho nas bordas enquanto tem o controle; o usuário pode intervir quando quiser. As senhas são sempre digitadas pelo
usuário, e o agente pede confirmação antes de comprar, pagar, publicar ou enviar dados pessoais.

Na barra dele: voltar, avançar, recarregar (ou parar enquanto carrega), o endereço (ou o que se quiser pesquisar),
**Pesquisar na página** (Ctrl+F), abrir a página no navegador do sistema e um menu com **Ampliar** e **Reduzir**
(Ctrl++ e Ctrl+-), **Copiar o endereço**, **Salvar a página como PDF** (Ctrl+P; vai para Downloads) e **Limpar os
dados do navegador** (cookies, logins e cache). O botão direito oferece as opções próprias de links, imagens e
texto. As páginas são pedidas no idioma da interface. Ao abrir o navegador, os outros painéis encolhem e, ao
fechá-lo, recuperam a largura.

## Tela (canvas)

Para páginas web, documentos longos, diagramas SVG ou programas que o usuário queira ver: o agente os mostra em um
painel ao lado do chat («Ver na tela»), com prévia e código. Cada alteração é uma nova versão (v1 de n).

- **Editar** (o lápis): você altera o conteúdo, com cores de sintaxe e a prévia embaixo enquanto escreve. **Salvar
  versão** (Ctrl+S) salva como uma nova versão marcada como sua; **Descartar** deixa como estava. O agente fica sabendo
  da sua alteração na sua próxima mensagem e parte da sua versão.
- **Pedir uma alteração** (o balão): selecione uma parte da tela e clique no botão; o chat fica pronto com esse trecho
  para você escrever o que mudar.
- **Ver alterações** (em «⋯»): o que mudou em relação à versão anterior, em verde o acrescentado e em vermelho o
  removido. Em «⋯» também estão Copiar, Salvar como… e Abrir no navegador.
- **Páginas web:** acima da página você escolhe a largura (Adaptável, Celular, Tablet ou Computador), o zoom e
  Recarregar. **Console** mostra os erros e mensagens do JavaScript; se houver erros, **Pedir que corrija** os leva ao
  chat. O agente também os recebe quando mostra ou altera a página.
  Se a página quiser se conectar a outro site da internet, a tela bloqueia e pergunta antes.
- **Ampliar** (ao lado do X): a tela ocupa a janela inteira; volta para junto do chat com Esc.
- **Exportar como** (em «⋯»): um documento para PDF, Word, HTML ou imagem PNG; uma página web para PDF ou imagem; um
  desenho para PNG, PDF ou HTML; código para PDF ou HTML. **Salvar no projeto** copia a versão que você vê para a pasta
  de trabalho com o nome do conteúdo (sem substituir nenhum arquivo).
- **Documentos na tela:** quando o agente cria um Word, Excel, PowerPoint ou PDF, o cartão no chat tem **Ver**, que o
  abre na tela em modo leitura (também imagens, tabelas CSV e arquivos alterados que você clica no cartão de
  alterações, e o áudio e o vídeo com o seu reprodutor). Se o arquivo mudar, a tela mostra o novo. Em «⋯»: Abrir com o
  app padrão, Mostrar na pasta e Copiar o caminho; para corrigi-lo, **Pedir uma alteração** passa ao agente o nome e o caminho.
- **Baixar uma cópia…** salva uma cópia do arquivo onde você escolher (começa em Downloads): está no cartão do
  documento, em cada arquivo do cartão de alterações, no visualizador de imagens e em «⋯» da tela. No chat, os
  Markdown, CSV, HTML, SVG e textos que o agente cria também têm seu cartão.
- A seta ao lado do título lista tudo o que foi mostrado na conversa, e o botão da tela na barra superior (aparece
  quando a conversa tem algo na tela) a abre e fecha.
- O agente altera uma parte sem reenviar tudo (edit_canvas) e lê a versão atual, também a sua (read_canvas).

## Imagens

O agente pode criar imagens novas (fotos, ilustrações, logotipos, ícones, fundos, capas) no próprio computador: quando
você pede ou quando uma tarefa precisa (ilustrar um site, uma apresentação ou um documento). Também modifica uma imagem
que você já tem (com FLUX.2 [klein]). Enquanto cria, mostra o passo em que está, o tempo que falta e uma prévia; ao
terminar, a imagem aparece grande no chat com **Abrir** e **Mostrar na pasta**. Ela é salva na pasta “imagens” da
pasta de trabalho (ou do projeto), ou na que for escolhida nas Configurações.

- Funciona sem internet nem serviços externos, com stable-diffusion.cpp (MIT) e um modelo de imagem de licença livre
  (Apache-2.0 ou MIT): **FLUX.2 [klein] 4B** (versátil e com texto dentro da imagem, o recomendado com placa de
  vídeo), **Z-Image Turbo** (mais realista, melhor com placa de vídeo) ou **Segmind Vega RT** (o mais rápido sem
  placa de vídeo, em 4 passos, com menos detalhe). No “Automático”, o Jayth escolhe conforme o
  computador. Sem placa de vídeo, o FLUX.2 leva cerca de 11 minutos por imagem (medido num notebook com um i5 de 4 núcleos).
- Na primeira vez é preciso instalá-lo (cerca de 5 GB, uma única vez): com **Instalar** no cartão que aparece no chat
  quando o agente precisa (depois, **Continuar**), ou em **Configurações › Imagens**. Dá para ver o progresso,
  cancelar, e o download continua se for interrompido. **Remover** apaga os arquivos.
- Tempo: com placa de vídeo, menos de um minuto por imagem; sem ela, vários minutos (por isso, sem placa de vídeo as
  imagens são criadas em 512 px). Muda-se em Configurações › Imagens › “Tamanho das imagens”.
- Só é usado se o modelo de texto ativo não cria imagens sozinho (hoje nenhum dos que rodam no llama.cpp faz isso).
  Desativa-se com “Permitir que o agente crie imagens”.
- Cada imagem é uma ação de escrita: conforme o modo de permissão, é aprovada antes de ser criada e pode ser desfeita.
- Para gráficos de dados o agente usa Python, e para diagramas, SVG na tela.

## Vídeos

O agente monta vídeos MP4 no próprio computador, sem instalar mais nada: por cenas, cada uma com uma imagem (ou um
fundo colorido), um título, um texto embaixo e a sua locução, e com uma música de fundo que abaixa sozinha enquanto
alguém fala. Junta o que cria separadamente (imagens, voz e música) ou os seus próprios arquivos (fotos, capturas de
tela, logotipos, áudios). Peça assim: “faça um vídeo vertical para o TikTok da minha padaria, com três cenas, voz e
música”.

- Formatos: 16:9 (YouTube, apresentações), 9:16 (Reels, TikTok, Shorts) ou 1:1. Imagens de outra proporção aparecem
  inteiras sobre um fundo escurecido. Saem em 1080p; também em 720p ou 4k se você pedir.
- Cada cena dura o tempo da sua locução; o que é narrado também aparece embaixo como legendas, frase a frase. Entre as
  cenas há uma transição suave, e as imagens se movem devagar (aproximando, afastando ou para o lado).
- Leva mais ou menos o tempo que o vídeo dura, mais o tempo da voz. É salvo na pasta “videos” da pasta de trabalho e
  abre pelo chat ou pelo explorador de arquivos.

## Transcrever áudio e vídeo

O agente passa para texto qualquer gravação ou vídeo que você tenha (reuniões, aulas, entrevistas, notas de voz), mesmo
de horas: “transcreva esta reunião e liste as tarefas”. Salva o texto com a hora de cada parágrafo em “transcripciones”
e, se você pedir, as legendas (`.srt`). Tudo acontece no computador, com o mesmo reconhecimento de voz do ditado; com
uma placa NVIDIA é várias vezes mais rápido.

## Revisar muitos documentos
Para tirar os mesmos dados de muitos arquivos (contratos, notas fiscais, currículos, relatórios…; Word, Excel, PDF, também
escaneados, imagens e texto): «revise os contratos desta pasta e faça um Excel com a outra parte, a data de fim…».
- Lê os documentos **um a um**, cada um separadamente: funciona igual com 5 ou com 500 e com modelos pequenos.
- Cria um Excel (ou CSV) com uma linha por documento, uma planilha **Citações** com a frase literal de onde sai cada dado e,
  se você pedir, planilhas à parte (os que vencem entre duas datas, valores acima de uma quantia…).
- Se cada documento tem **várias linhas** (os produtos de um pedido, os itens de uma fatura), elas saem em sua própria planilha, uma
  por linha, com os nomes da sua lista de preços ou de produtos, se você a indicar. O que não estiver nela fica assinalado.
- Nos pedidos, a coluna **Válido** diz quais não contam porque outra mensagem os corrige, repete ou cancela.
- Jayth confere se cada citação, data e valor está mesmo no documento, e faz ele mesmo as contas com datas. O que não bate
  fica assinalado na coluna **A conferir**: vale a pena olhar no original. Não substitui um profissional.
- Também compara uns com os outros: assinala o documento a que falta um dado que quase todos têm ou o valor que não se
  parece com os demais (num digitalizado, costuma ser um zero mal lido).
- As listas que pede («diz-me quais vencem entre janeiro e março») são tiradas da tabela pelo Jayth, não pelo modelo. E se
  a resposta mencionar algo que não está nos documentos ou deixar algum de fora, ele manda corrigi-la.
- Se for interrompido (o computador desliga, você aperta Parar), ao pedir o mesmo **continua de onde parou**.
- Demora: num computador sem placa de vídeo, de um a três minutos por documento de poucas páginas. Dá para deixar à noite:
  enquanto Jayth trabalha, o computador não suspende sozinho (sim, ao fechar a tampa); melhor com o carregador ligado.

## Contas com tabelas
«Com estes pedidos, a lista de preços e o estoque, diga quanto cobro de cada cliente e o que falta comprar». O agente soma, agrupa e
cruza vários arquivos do Excel, CSV ou LibreOffice e deixa cada resultado em uma planilha de um Excel novo.
- Quem faz a conta é o **Jayth**, lendo os arquivos: o modelo só diz que conta quer. Ele não copia os números, então não pula linhas
  nem troca valores. Não é preciso ter Excel nem Python.
- Se algo está em uma tabela e não na outra (um produto sem preço, um ingrediente que não está no estoque), ele avisa.
- Seus arquivos não são alterados: o resultado vai para um novo. «Tomate» e «tomate», ou «Pérez» e «Perez», contam como o mesmo.
- Se um pedido diz «pães franceses» e a sua lista «Pão francês», ele cruza os dois do mesmo jeito e diz quais nomes igualou.
- Também serve para a papelada: com as **faturas e os pagamentos**, o que falta pagar, quanto você deve a cada fornecedor e o que
  vence; com as **cotações de vários fornecedores**, o preço por unidade e qual compensa; e nas suas, o desconto e o total. Avisa
  da fatura repetida e da que não fecha.
- Se depois você pedir outra planilha, ela entra no mesmo Excel. Um arquivo seu não é sobrescrito: o resultado vai com outro nome.

## Conhecimento

Em **Configurações › Conhecimento** você escolhe pastas (notas, documentos, projetos) e o agente pesquisa nelas pelo
significado, não só por palavras exatas (“quanto custou consertar o carro?” encontra a nota da nota fiscal do carro),
sem precisar lê-las inteiras: ideal com modelos locais, que têm pouca memória de conversa. Ele faz isso com um
buscador pequeno que roda no computador (Qwen3-Embedding 0.6B, 640 MB, baixado uma vez) e entende espanhol, inglês,
português e muitos outros idiomas. Aceita texto, código, Markdown, Word, Excel, PowerPoint, PDF (também escaneados),
LibreOffice, EPUB e RTF.

- **Busca por significado:** **Instalar** (uma vez).
- **Pastas de conhecimento:** **Adicionar pasta…** e **Remover**.
- **Índice:** quantos arquivos e fragmentos tem e quando foi atualizado; **Atualizar o índice** (só relê o que é novo
  ou mudou) e “Atualizar o índice ao abrir o Jayth”.
- Se uma pasta está num disco que não está conectado, o que já foi lido é mantido para quando você o conectar de novo.
- O agente o usa só quando precisa (p. ex. “segundo as minhas notas…”) e cita de qual arquivo sai cada dado.

## Controle do computador e outros programas

O agente pode abrir programas e arquivos, ler os botões e campos de qualquer janela (acessibilidade do sistema),
clicar, arrastar, digitar, pressionar atalhos, gerenciar janelas, usar a área de transferência e fazer capturas da
tela ou de uma janela; com várias telas, da que for preciso. Enquanto ele controla, aparecem um brilho nas bordas da
tela e o ponteiro dele. Ativa-se ou desativa-se em **Configurações › Ferramentas › Permitir o controle do computador**.
No macOS é preciso dar ao Jayth as permissões de **Gravação de Tela** e **Acessibilidade** (Ajustes do Sistema ›
Privacidade e Segurança). No Linux com X11 funciona como está (para listar janelas é necessário o `wmctrl` ou o
`xdotool`). No Wayland, a captura usa `grim`, `gnome-screenshot` ou `spectacle`; o mouse e o teclado, `dotool` ou
`ydotool`; as janelas podem ser controladas no Sway, no Hyprland e no KDE (com `kdotool`), não no GNOME. Ler e clicar em
botões pela acessibilidade funciona igual nos dois; se faltar algo, o Jayth diz o que instalar.

## Modelos

- **Modelos** (menu do perfil, ou Configurações › Modelos › Gerenciar modelos…): lista dos modelos instalados com
  tipo, variante e tamanho. **Usar este**, **Adicionar modelo…**, **Localizar…** (se você moveu o arquivo),
  **Pesquisar em uma pasta…**, **Abrir pasta**, **Remover da lista** e **Excluir arquivos…**.
- **Adicionar um modelo** (assistente): catálogo de modelos abertos do Hugging Face marcados conforme caibam no
  computador (Agente = usa ferramentas; Visão = entende imagens; Raciocina = pensa antes de responder) e, ao digitar na busca, os de qualquer autor, um repositório
  digitado manualmente (usuário/Modelo-GGUF), um arquivo .gguf próprio ou uma pasta com o modelo original
  (config.json + .safetensors), que o Jayth converte para GGUF no computador. Escolhe-se a quantização (a recomendada
  vem marcada) e, se existir, “Permitir que veja imagens” (visão), para que o modelo veja imagens e capturas.
- **IA gratuita na nuvem** (assistente de configuração, ideal em computadores sem placa de vídeo): a primeira opção de “Escolha o modelo”. Escolhe-se o serviço (Gemini do Google ou Groq), **Abrir a página da chave**, cria-se a chave gratuita, cola-se e **Testar**: o Jayth escolhe um modelo rápido, verifica que responde e o salva como um serviço em **Modelos por API…** (a chave, criptografada). Em um computador sem placa de vídeo que acelere (ou um Mac com chip Apple de menos de 16 GB), o assistente a recomenda e a deixa marcada. As ações continuam acontecendo no computador com as mesmas permissões; os planos gratuitos têm limites diários e podem usar o que é enviado para melhorar seus produtos, então para dados privados é melhor um modelo local.
- **Modelos por API…**: OpenAI, Claude, Gemini, Ollama, LM Studio, Magnitude ou outro servidor compatível com OpenAI (também um
  próprio com llama.cpp, vLLM ou SGLang, na sua rede ou pelo Tailscale: o Jayth o trata como servidor próprio, sem
  chave). Também em
  **Configurações › Modelos › Provedor** (URL, nome do modelo e chave). Com um modelo por API, o Jayth pergunta ao
  serviço quanto contexto e quanta saída esse modelo aceita e usa esses valores (a conversa, até 200.000 tokens por
  passo para conter o gasto; muda-se em Configurações › Modelos), se adapta sozinho se o serviço rejeitar algum
  parâmetro e oferece ao agente **ajudantes**: subtarefas feitas por outras cópias do modelo, várias ao mesmo tempo, das
  quais só volta o relatório. O agente decide o que cada ajudante pode fazer (só ler e pesquisar, também alterar
  arquivos de algumas pastas específicas, ou ainda executar comandos) e responde por isso: o que o ajudante faz aparece
  no chat, pode ser desfeito e, se precisar de uma permissão do usuário, ela é negada e o próprio agente faz. A
  delegação pede permissão ao usuário como a ação equivalente pediria. O mesmo diálogo mostra o **consumo** de cada
  serviço salvo: solicitações, tokens e custo aproximado de hoje, dos últimos 30 dias e no total, por modelo; os limites
  da conta segundo a última resposta do serviço; o saldo, se o serviço informar (OpenRouter, DeepSeek); e avisa sobre os
  modelos novos ou retirados. **Consumo oficial** abre a página do serviço com o valor e o plano reais (o Jayth só conta
  o que foi enviado a partir deste computador) e **Preço de um modelo…** serve para informar o preço de um modelo que o
  Jayth não conhece. No chat, cada turno com um modelo por API termina dizendo quantos tokens gastou e o custo
  aproximado. Esses serviços pensam sem mostrar e entregam cada ação de uma vez, então o chat pode passar um tempo
  dizendo que o serviço está preparando a resposta; se uma solicitação travar, o Jayth a interrompe e pede ao modelo que
  continue.
- **Na medida de cada modelo:** os passos, o tamanho das respostas, quanto texto recebe de cada ação, as imagens que ele
  lembra e quantos arquivos lê ao mesmo tempo são calculados conforme o modelo que você usa: um mais capaz trabalha em
  escala maior sem você mexer em nada. Se você definir um valor em Configurações, vale o seu.
- **Ligar ou desligar o modelo:** chip do modelo › **Motor**, ou o botão **Ligar modelo** do aviso. Ligado, ele
  ocupa memória e responde na hora; desligado, libera a memória.
- Os downloads mostram porcentagem, velocidade e tempo, continuam de onde pararam se forem interrompidos e são
  verificados com SHA-256.
- Se for publicada uma versão nova de um dos seus modelos, o Jayth avisa (desativa-se em Configurações › Atualizações).

## Que computador eu preciso

A velocidade do agente depende do computador: o modelo lê (mensagem, instruções, arquivos) e escreve com o processador
ou a placa de vídeo. **Mínimo:** processador de 4 núcleos (2018 ou mais novo), 8 GB de RAM (16 recomendados), uns 10 GB
livres e modelos pequenos como o Gemma 4 E4B; sem placa de vídeo ele lê uns 22 tokens/s e escreve uns 5 (medido num
i5-8250U), e a primeira resposta de cada conversa pode levar alguns minutos. **Recomendado:** 16 GB ou mais e uma placa
de vídeo com 8 GB (NVIDIA, AMD ou Intel Arc) ou um Mac com chip Apple e 16 GB, para modelos médios (8–14 B), várias vezes
mais rápido. **Ideal:** placa com 16–24 GB ou Mac com 32 GB ou mais, para modelos grandes (27–32 B), os melhores como
agentes. **Sem limites:** estações de trabalho ou servidores com muita RAM (de 256 GB a mais de 1 TB) e várias placas
de vídeo, um Mac Studio com 192–512 GB ou vários computadores juntos, para modelos enormes (Qwen3.5 397B, GLM-5,
DeepSeek V4 ou Kimi K3, que ocupa a partir de 466 GB em 1 bit): o Jayth divide o modelo entre placas de vídeo e RAM e,
com **Máquinas grandes e vários computadores** (Configurações › Desempenho), também entre vários computadores da rede.
Sem um computador potente, um modelo por API (Claude, Gemini, OpenRouter) é rápido em qualquer computador,
pagando ao serviço. Se estiver lento: um modelo menor, **Otimizar para este computador** ou um modelo por API.

## Motor e desempenho

O Jayth baixa a versão oficial do llama.cpp adequada ao computador: Metal em Mac com Apple Silicon, CUDA para NVIDIA,
Vulkan para AMD ou Intel Arc, ou CPU. Em **Configurações › Desempenho**: **Trocar ou atualizar o motor…**,
**Pré-aquecer ao ligar o modelo**, **Memória da conversa (contexto)** (por padrão **Automático**: todo o contexto que
o modelo suporta de fábrica, reduzido se a memória dele não couber no computador; com **Contexto comprimido** cabe o
dobro ou mais; no automático, o Jayth só comprime se o contexto inteiro não couber), **Desligar o modelo se não for usado por**, e em
**Configurações do motor**: Threads da CPU, Threads ao ler (automático: sem placa de vídeo lê com todos os threads do processador), Camadas na GPU (o automático divide o modelo entre GPU e RAM), Tamanho do
lote, Contexto comprimido, Flash attention, Aceleração ao escrever, mmap, travar na RAM e a porta local. As alterações do motor são aplicadas
ao reiniciar o modelo (**Reiniciar modelo**). O log do motor fica em **Configurações › Log do modelo**.

- **Aceleração com placa de vídeo:** o Jayth detecta a placa do computador e escolhe sozinho o motor adequado: CUDA para
  NVIDIA (a versão 13 ou 12 conforme o driver e a idade da placa), Vulkan para placas AMD e Intel Arc dedicadas, Metal
  nos Mac com Apple Silicon, ou o processador se não houver uma placa que ajude (as integradas costumam ser mais lentas
  que ele). O motor divide sozinho o modelo entre a placa e a RAM. Se mais tarde o computador tiver uma placa que o
  motor não aproveita, o Jayth oferece instalar o motor acelerado com um clique (dá para desativar em “Sugerir o motor
  acelerado”). Se a placa falhar ao carregar um modelo (por exemplo, por falta de memória), o Jayth o liga no
  processador e avisa. Nesta página aparece o que acelera o modelo e quantas camadas estão na placa. “Trocar ou
  atualizar o motor…” permite escolhê-lo manualmente e atualizá-lo para a versão mais recente.
- **Otimizar para este computador** (Configurações › Desempenho): em vez de estimar, mede de verdade com o modelo
  ativo (alguns minutos, com o modelo desligado enquanto isso): testa threads e flash attention com o llama-bench e a
  “Aceleração ao escrever” (decodificação especulativa: **MTP**, para modelos que trazem essas camadas, como Qwen 3.5 e
  3.8, e **n-gramas**, que acelera ao reescrever código ou texto), e fica com o mais rápido. O resultado aparece embaixo
  (“lê … tok/s · escreve … tok/s”). A “Aceleração ao escrever” também pode ser escolhida à mão em Configurações do motor.
- **Compartilhar o modelo com seus outros computadores** (Configurações › Desempenho): o modelo de um computador potente
  pode ser usado em outro Jayth, ou em qualquer programa compatível com OpenAI, na sua rede. **Copiar o endereço** e
  **Copiar a chave** dão o que é preciso colocar no outro computador, em Configurações › Modelos › Provedor. Sempre pede
  a chave e deixa de ser compartilhado ao fechar o Jayth ou desligar o modelo. Atende várias pessoas ao mesmo tempo,
  tantas quantas couberem no contexto do modelo (até 8; o número aparece nessa mesma opção); a velocidade do computador
  se divide entre quem estiver perguntando naquele momento.
- **Memória:** ao ligar o modelo, o Jayth avisa se ele não cabe no computador (vai ficar muito lento e é melhor uma
  variante menor) ou se naquele momento outros programas ocupam a memória. A memória que o llama.cpp guarda de conversas
  anteriores se ajusta sozinha ao que sobra, para não tirá-la do modelo.

## Configurações

Abrem-se pelo menu do perfil (**Configurações**). As alterações são salvas sozinhas. Cada opção mostra só o nome: a explicação aparece ao passar o mouse sobre o **?** ao lado dela, e ao clicar nele ela se abre embaixo. No alto, “Pesquisar configuração” encontra qualquer opção pelo nome ou pela explicação (e abre as explicações que correspondem). Páginas e opções (com o nome
exato):
- **Geral:** “Idioma da interface”, “Tema”, “Tamanho do texto”, “Animações (aparição de mensagens, barra
  lateral, avisos)”, “Barra de título integrada à janela” (só Windows).
  - **Editor do Jayth Code:** “Salvar arquivos automaticamente”.
  - **Inicialização e janela:** abrir o Jayth ao iniciar o sistema (minimizado na bandeja), “Ligar o modelo ao abrir
    o Jayth”, “Ao fechar a janela, continuar funcionando na bandeja do sistema”, “Avisar quando o agente precisar da
    minha aprovação”, “Atalho da janela rápida”.
- **Personalização:** “Como você quer ser chamado?”, “O que o Jayth deveria saber sobre você?”, “Como você quer que
  ele responda?”, “Idioma das respostas”, “Instruções adicionais para o agente”.
  - **Memória:** “Usar a memória (lembrar coisas entre conversas)”, a lista de lembranças (adicionar, editar ou
    apagar) e **Apagar toda a memória**.
- **Voz:** “Voz para ler em voz alta”: Automática (a melhor que houver no computador para ler com fluidez: se o modelo
  de texto também fala, ele; senão, o modelo de voz se estiver baixado —sem placa de vídeo, as naturais, mais rápidas, a
  menos que você escolha uma voz para esse idioma—; senão, as naturais; senão, a do sistema), Modelo de voz (ZONOS3,
  VoxCPM2…), Natural (Kokoro), Microsoft Azure com sua chave, Servidor de voz por API (compatível com OpenAI) ou a do
  sistema; “Tipo de voz” (feminina ou masculina), “Velocidade de leitura” e **Testar a voz** com seu “Idioma do teste”
  (diz qual voz vai soar e por quê). O Jayth lê cada resposta no idioma dela e como uma pessoa diria: não lê o código
  (diz que há código), de um comando diz o programa e a ação, de um caminho ou de um site só o nome, as tabelas por
  linhas e cada item de uma lista como uma frase; abreviações, unidades e datas por extenso; os nomes de arquivo com a
  extensão; o que está em outro idioma (um comando, uma frase em inglês entre aspas) soa nesse idioma com a mesma voz; e
  faz pausas medidas entre frases e parágrafos.
  - **Modelos de voz** (llama.cpp, o mesmo motor dos modelos de texto): “Modelo de voz” (ZONOS3 Mini, da Zyphra, 2 GB:
    feminina e masculina na maioria dos idiomas —Ximena e Rodrigo em espanhol, Leonor e Thiago em português, Ginevra e
    Lorenzo em italiano, Liesel e Wolfgang em alemão, Gaspard em francês, várias em inglês— e clonagem; VoxCPM2, da
    OpenBMB, 3,6 GB: além disso cria vozes a partir de uma descrição; Qwen3-TTS, da Alibaba, 2,5 GB: apenas clona, em
    10 idiomas, e é mais lento), **Baixar o modelo de voz**, **Instalar o motor** se faltar, **Remover o modelo de
    voz** e “Voz em <idioma>” (para o idioma do teste: uma do modelo ou uma de Minhas vozes; Automática escolhe pelo
    tipo de voz). Tudo funciona sem internet; sem placa de vídeo o ZONOS3 fica um pouco mais lento que o tempo real.
  - **Minhas vozes**: **Criar minha voz…** (gravá-la lendo um texto curto, ou escolher um arquivo de áudio ou de
    vídeo; com nome, idioma, tipo, **Ouvir** para conferir a gravação e a confirmação de que é a sua voz ou de que
    você tem permissão), **Criar voz por descrição…** (com o VoxCPM2, descrevendo-a, por ex. “A young woman, warm and
    calm”) e **Remover esta voz**. Ao gravar ou escolher o arquivo, o Jayth verifica a gravação (quanta voz útil tem,
    se está baixa, saturada ou com ruído de fundo) e dá dicas concretas antes de salvá-la; ao salvá-la, prepara uma
    cópia limpa para os modelos que clonam (sem silêncios longos nem zumbido e com volume normal), e ao ler a ajusta
    ao volume das outras vozes. Com uma voz escolhida na lista: **Ouvir a gravação**, **Testar como lê** (uma frase
    com essa voz) e **Usar para ler**. Ao criá-la, ela fica escolhida para ler no idioma dela: o botão de ouvir de
    cada resposta lê com ela e o agente pode criar áudios com a sua voz. Ficam guardadas na pasta de dados (voces/) e
    são usadas com os modelos que clonam ou com um servidor por API que permita isso.
  - **Servidor de voz por API**: “Endereço do servidor de voz” (por ex. http://192.168.1.20:8080/v1: a OpenAI, ou um
    llama-server com um modelo de voz em outro computador da rede, que também clona Minhas vozes), “Chave do servidor de
    voz”, “Modelo no servidor” e “Voz no servidor”.
  - **Vozes naturais** (Kokoro): **Preparar as vozes naturais** (cerca de 400 MB; espanhol, inglês, português, francês e
    italiano), **Reinstalar as vozes naturais** e **Remover as vozes naturais**. Azure: “Chave do Azure Speech” e
    “Região do Azure Speech”. Se a voz escolhida não iniciar, a voz do sistema faz a leitura e o motivo é mostrado.
  - **Ditado**: “Idioma do ditado” (por padrão o da interface, ou detectar) e “Precisão do ditado”: os modelos Whisper,
    do menos ao mais preciso e lento (Tiny, Base, Small, Medium, Turbo e Large-v3); por padrão “Automática”, que escolhe
    conforme o processador e a memória do computador (por ex. Medium num notebook de 4 núcleos). O modelo escolhido é
    baixado na primeira vez que é usado, e os modelos do ditado também são atualizados em Configurações › Atualizações.
    Com uma placa NVIDIA com espaço livre, o ditado a usa e fica mais rápido.
  - **O agente também cria áudio**: se você pedir, ele converte um texto em um arquivo de áudio com uma voz (narrações,
    locuções, vozes para vídeos), diz quais vozes existem e cria vozes novas (por descrição ou clonadas de um áudio;
    você confirma cada clonagem).
- **Modelos:** o modelo ativo, **Gerenciar modelos…**, **Adicionar modelo…**, **Assistente de configuração…** e “Pasta
  onde os modelos são baixados”.
  - **Provedor:** “Qual motor o agente usa?” (local ou servidor externo), “URL do servidor externo (termina em /v1)”,
    “Nome do modelo nesse servidor”, “Chave de API (se o servidor pedir)” e **Testar conexão**. A chave fica guardada criptografada no computador, não no arquivo de configurações.
  - **Gastos com modelos por API:** “Avisar se uma conversa passar de (US$)”, “Avisar se o gasto do dia passar de (US$)”
    “Ao avisar, pausar a tarefa até você dizer se continua” e “Máximo de conversa enviado em cada passo”.
- **Geração:** “Pensar a fundo por padrão (respostas melhores, mais lento)”, “Parâmetros de amostragem” (recomendados
  para o modelo ativo ou personalizados), “Temperatura”, “Tamanho máximo de cada resposta (tokens)” (automático: tudo o
  que o modelo permitir).
  - **Amostragem avançada:** “Top-p”, “Top-k”, “Min-p”, “Penalidade de repetição”, “Semente” e **Restaurar valores
    recomendados**.
- **Desempenho:** **Trocar ou atualizar o motor…**, “Pré-aquecer ao ligar o modelo”, “Memória da conversa
  (contexto)”, “Desligar o modelo se não for usado por”.
  - **Configurações do motor:** “Threads da CPU”, “Threads ao ler”, “Camadas na GPU”, “Tamanho do lote”, “Contexto comprimido”, “Flash
    attention”, “Carregar o modelo com mmap (inicialização mais rápida)”, “Travar o modelo na RAM (evita que o sistema
    o mova para o disco)”, “Porta local do motor”.
  - **Máquinas grandes e vários computadores:** “Dividir o modelo com outros computadores da rede” (um endereço
    IP:porta por linha), “Emprestar este computador a outro Jayth” (botão **Emprestar este computador** / **Parar de
    emprestar**; inicia o servidor RPC do llama.cpp, sem senha: só em redes de confiança), “Porta para emprestar este
    computador” e “Argumentos extras do motor (avançado)” (por ex. `-sm row -ts 3,1`, `--numa distribute`,
    `-ot exps=CPU`; não permitem mudar o modelo, o endereço nem a porta).
  - **Downloads:** “Conexões simultâneas ao baixar modelos”.
  - “Compartilhar o modelo com seus outros computadores”, com **Copiar o endereço** e **Copiar a chave**.
- **Agente e permissões:** “Permissões padrão”, “Pasta de trabalho do modo Chat”, “Comandos permitidos sem perguntar”,
  “Se você não responder a uma permissão” (esperar, ou negar após 5, 10, 30 ou 60 minutos e seguir) e “Permissões que
  você deu para sempre” (com **Esquecê-las**).
  - **Limites:** “Máximo de passos por tarefa”, “Tempo máximo de cada comando”, “Máximo de texto que o modelo recebe
    de cada ação”, “Enviar capturas e imagens ao modelo (se ele tiver visão)”, “Imagens recentes que ele lembra”. Os que
    estão em “automático” são calculados conforme o modelo (clique no **?** para ver o valor atual).
- **Ferramentas:** “Permitir o acesso à internet (pesquisar, ler páginas e baixar)”, “Permitir o controle do
  computador (mouse, teclado, capturas)”, “Ferramentas carregadas” (por padrão, só as que cada tarefa precisa: o
  agente tem as básicas à mão e ativa os outros grupos —web, navegador, controle do PC, documentos, Python, imagens,
  agenda e cada conector— quando precisa; assim o modelo local tem mais memória e responde antes).
  - **Ferramentas disponíveis:** cada ferramenta do agente pode ser desligada separadamente.
  - **Pesquisa na web:** “Buscador” (automático com DuckDuckGo e Bing, sem chave; Brave Search ou SearXNG), “Chave do Brave
    Search”, “URL do SearXNG”.
  - **Serviços com a sua conta:** cartões para conectar serviços online (**Conectar**, **Desconectar**, **Configurar
    Google…**).
  - **Conectores MCP:** predefinições, adicionar (**Adicionar e testar**), testar e remover conectores.
- **Conhecimento:** busca por significado (**Instalar**), pastas (**Adicionar pasta…**, **Remover**), índice
  (**Atualizar o índice**) e “Atualizar o índice ao abrir o Jayth”.
- **Imagens:** “Permitir que o agente crie imagens”.
  - **Modelo de imagem:** “Modelo escolhido” (Automático, FLUX.2 [klein] 4B, Z-Image Turbo ou Segmind Vega RT), o seu estado e **Instalar**,
    **Cancelar** ou **Remover**.
  - **Imagens criadas:** “Tamanho das imagens” (Automático, 512, 768 ou 1024 px) e “Pasta onde são salvas”.
- **Música:** o agente cria músicas (voz e acompanhamento) ou trilhas sem letra para vídeos, apresentações ou anúncios
  quando você pede, no seu computador e sem internet. Com placa de vídeo leva alguns minutos; sem ela, usa um modo
  rápido (um pouco menos de qualidade) e leva cerca de 6 minutos para cada 20 segundos de música. “Modelo de música”:
  YuE2 3B (5 GB, só uso não comercial) ou MiniMax Music 3 (15 GB, mais qualidade, uso comercial permitido exibindo o
  nome dele; melhor com uma placa de vídeo de 16 GB), com **Baixar o modelo de música**, **Instalar o motor** se
  faltar e **Remover o modelo de música**; avisa se o computador tiver pouca memória. Não imita artistas reais nem
  copia músicas: o estilo é descrito com gêneros, andamento, instrumentos e voz, e a letra é original.
- **Dados e privacidade:** “O que sai deste computador” (o que cada serviço recebe com as configurações atuais) e “Neste
  computador”: a pasta de dados (**Abrir pasta**).
  - **Conversas:** **Exportar conversas (Markdown)…**, liberar espaço de imagens não usadas e apagar todas as
    conversas.
- **Log do modelo:** o log do motor llama.cpp (para diagnóstico) e **Atualizar**.
- **Atalhos de teclado:** a lista de atalhos.
- **Atualizações:** tudo o que se atualiza, num só lugar.
  - **Jayth:** a versão instalada, **Verificar atualizações**, “Avisar quando houver uma nova versão do Jayth” e
    “Baixar as atualizações em segundo plano e instalá-las ao fechar o Jayth”.
  - **Motores e modelos:** o que o Jayth usa por dentro para cada coisa: o motor dos modelos (llama.cpp, também para a
    voz e a memória), o das imagens (stable-diffusion.cpp), os modelos de imagens, voz e memória, e os ambientes Python
    do ditado, das vozes naturais e da análise de dados. “Quando houver uma versão nova”: me avisar (padrão), instalar
    sozinha em segundo plano ou nada (você verifica). “Versões anteriores”: manter a anterior para poder voltar a ela
    (padrão), apagá-las ao atualizar para economizar espaço ou manter todas. **Buscar versões novas agora** e a lista
    do que está instalado: versão, tamanho, a versão nova se houver e as anteriores guardadas; cada um com seu próprio
    modo (Igual ao geral, Automático, Me avisar ou Só quando eu pedir) e os botões **Atualizar para…**,
    **Voltar para…** e **Apagar as anteriores**.
    - Como funciona: a busca é feita uma vez por semana. O novo é instalado ao lado do que funciona, verifica-se que
      inicia e só então é usado; se falhar, você continua com o que tinha. Dos motores são oferecidas as compilações
      oficiais publicadas há pelo menos um dia; os modelos novos chegam pelo catálogo do projeto (sem esperar uma
      versão do Jayth) e os ambientes Python passam a versões já testadas. Tudo é baixado de fontes oficiais e
      verificado com SHA-256. Se o modelo não iniciar com um motor recém-atualizado, o Jayth volta sozinho ao anterior
      e não oferece essa versão de novo. Ao voltar a uma versão anterior, esse componente fica em “Só quando eu pedir”.
      Uma compilação própria do motor não é alterada.
  - **Modelos de texto:** “Avisar quando sair uma nova versão dos meus modelos” (mesma família, tamanho e variante;
    você é avisado, nada muda sozinho).
- **Sobre:** versão, autor e licença (**Ver a licença**, **Política de marca**), **Atualizações** e
  **Abrir no GitHub**.
  - **Feedback:** **Relatar um erro…** e **Sugerir uma melhoria…**.
  - **Apoiar o Jayth:** **Apoiar o Jayth** (abre a página com as formas de apoiar o projeto) e **Dar uma estrela no GitHub**.

## Personalização e memória

Em **Personalização** você diz ao agente como deve chamar você, o que saber sobre você, como responder (estilo), em
que idioma responder (Automático = o idioma da sua mensagem) e instruções adicionais. A **memória** guarda
preferências duradouras entre conversas (o agente as salva quando você as diz, ex.: “uso pnpm”); pode ser revisada,
editada ou apagada em Personalização › Memória e pode ser desligada. O chat temporário não a usa.

## Assistentes e habilidades

Menu do perfil › **Assistentes e habilidades**. Um **assistente** é um agente com instruções e arquivos de referência
próprios (ex.: “Revisor de estilo”); escolhe-se com **+ › Usar um assistente** na caixa de mensagem. Uma
**habilidade** é um procedimento que o agente usa quando ele se encaixa na tarefa (ex.: “Redigir relatórios executivos
e entregá-los em Word”); são criadas, importadas, ativadas ou desativadas na aba Habilidades (**Adicionar exemplos**
traz algumas de amostra).
**Importar…** aceita uma pasta com `SKILL.md`, um `.md` avulso ou um `.zip` como os das lojas de habilidades (também
pacotes com várias); se uma tiver frases típicas de injeção de instruções, o Jayth avisa.

## Tarefas agendadas

Menu do perfil › **Tarefas agendadas**. Uma tarefa é um encargo que o agente faz sozinho no horário marcado (Uma vez,
Todos os dias, De segunda a sexta, Toda semana nos dias escolhidos ou Em intervalos) e avisa ao terminar: **Nova
tarefa**, nome, o que deve fazer, quando, como age (permissões), **Executar agora** e **Ver último resultado**. As
tarefas são executadas enquanto o Jayth estiver aberto (inclusive na bandeja). O agente também pode agendá-las se você
pedir. Se uma tarefa falhar (sem internet, o modelo não responde…), o Jayth tenta de novo após 2, 10, 30 e 120 minutos
antes de desistir, e avisa você.

## Janela rápida

Uma barrinha para perguntar ao Jayth a partir de qualquer programa: atalho **Ctrl+Alt+J** (muda-se ou desativa-se em
Configurações › Geral › Atalho da janela rápida) ou **Pergunta rápida** na bandeja. **Com captura** anexa uma imagem
do que estava na tela (Ctrl+S). Enter envia, Esc fecha.

## Conectores MCP e pesquisa na web

- **Conectores MCP** (Configurações › Ferramentas): ampliam as ferramentas do agente com o padrão Model Context
  Protocol (arquivos, memória, navegador Playwright, Git, Fetch, GitHub…). Há predefinições que preenchem o
  formulário; podem ser um programa do computador (comando e argumentos; muitos precisam de Node.js ou uv) ou um
  serviço remoto (endereço e chave). **Adicionar e testar** os conecta; se o serviço pedir login, a página dele se
  abre (depois, **Entrar** ou **Sair** na linha dele).
- **Serviços com a sua conta** (Configurações › Ferramentas): tudo é opcional; o Jayth funciona localmente e sem
  internet. Há cartões para Higgsfield (imagens e vídeo com IA na nuvem, com os seus créditos), Notion, Canva, Gmail,
  Google Drive, Google Calendar, Linear, Jira e Confluence, e Hugging Face (sem conta). **Conectar** abre a página do
  serviço no navegador: o usuário entra lá e autoriza; o Jayth nunca vê a senha e guarda a permissão criptografada no
  computador (ela se renova sozinha). **Desconectar** a esquece. Gmail, Drive e Calendar pedem antes **Configurar
  Google…**: criar uma vez um “ID do cliente OAuth” do tipo “App para computador” no Google Cloud (com as APIs de MCP
  ativadas e o e-mail como usuário de teste) e colar o ID e a chave secreta; serve para os três.
- Se uma tarefa precisar, o agente pode propor conectar um serviço: o cartão dele aparece no chat com **Conectar** e,
  ao terminar, **Continuar**. O que mudar algo na conta (enviar, publicar, gastar créditos) sempre pede aprovação,
  inclusive no modo Automático; ler, não.
- **Pesquisa na web:** funciona sem configurar nada: DuckDuckGo e, se ele pedir verificação (o Jayth não a contorna), o Bing pelo motor do navegador integrado, sem exibi-lo. A Wikipedia fica como último recurso. Uma chave do Brave Search ou uma instância própria do SearXNG são opcionais.

## Idioma da interface

O Jayth está em espanhol, inglês, português (Brasil), francês, alemão, italiano,
japonês e chinês simplificado. Na primeira vez, usa o idioma do
sistema (inglês, se não for nenhum destes); muda-se em
**Configurações › Geral › Idioma da interface** e o Jayth se oferece para reiniciar e aplicá-lo. O idioma em que o
agente responde é outra coisa: por padrão, o da mensagem do usuário (Configurações › Personalização › Idioma das
respostas).

## Atualizações

Quando há uma versão nova, o Jayth a baixa em segundo plano (o botão da barra lateral mostra “Baixando
atualização… %”) sem interromper nada. Ao terminar, o botão passa a **Reiniciar para atualizar**: ao clicar nele, o
Jayth fecha, a versão nova é instalada (com uma janelinha “Atualizando…”) e ele abre de novo. Se você não clicar, ela
é instalada sozinha ao fechar o Jayth. Ao abrir a versão nova, aparece um aviso com link para as **Novidades**. É
possível verificar manualmente no menu do perfil › **Verificar atualizações** e desativar o download automático em
Configurações › Atualizações. Conversas, configurações e modelos são mantidos ao atualizar.

## Onde tudo fica salvo

- **Configurações, conversas, motor e modelos:** Windows `%LOCALAPPDATA%\Jayth`, macOS `~/Library/Application
  Support/Jayth`, Linux `~/.local/share/jayth` (o caminho real deste computador vem nos dados desta versão).
- **Pasta de trabalho do modo Chat:** por padrão `Documentos/Jayth`; muda-se em Configurações › Agente e permissões.
- **Pasta de modelos:** muda-se em Configurações › Modelos. Os modelos de imagem ficam na subpasta `imagen`, e o motor
  de imagens, junto ao do llama.cpp (`runtime/imagen`).
- **Se algo se danificar:** o Jayth guarda uma cópia do arquivo danificado e recupera o que puder ser lido. Se o disco
  ficar cheio, ele avisa e tenta salvar de novo sozinho.
- **Modo portátil:** um arquivo `portable.txt` junto ao programa salva tudo em `userdata/` ao lado dele (para um
  pendrive USB).
- **Privacidade:** tudo fica no computador; o Jayth não envia conversas nem arquivos a nenhum servidor. Ele só usa a
  internet para baixar modelos e motores, verificar atualizações e as ferramentas web que o usuário permitir (ou ao
  usar um modelo por API, que recebe as mensagens dessa conversa). Comentários e relatórios só saem do computador quando o usuário clica em **Enviar**.
- **Desinstalar:** Windows, Configurações › Aplicativos › Jayth › Desinstalar; macOS, arrastar o Jayth para a
  Lixeira; Linux, apagar o AppImage. Os dados e modelos não são apagados ao desinstalar.

## Feedback e ajuda

Menu do perfil › **Enviar feedback…** ou **Relatar um erro…** (também em Configurações › Sobre): o usuário
revisa o texto antes de enviá-lo. Abaixo de cada resposta, **Relatar um problema com esta resposta**. Com **Enviar**, o comentário chega diretamente e de forma privada à equipe do Jayth (não é publicado e não precisa de conta); **Publicar no GitHub** abre, em vez disso, uma issue pública no GitHub. Se o Jayth tiver um erro inesperado, ele o guarda no computador (sem caminhos pessoais) e oferece **Enviar relatório…**; nunca o envia sozinho. O
projeto está em https://github.com/Json-Tuiran/jayth.ai (downloads em Releases).

## Problemas frequentes

- **“O modelo está desligado” ou não responde:** clicar em **Ligar modelo** (ou escrever: o Jayth o liga sozinho). Se
  não iniciar, o motivo aparece no aviso e em Configurações › Log do modelo; costuma ser memória insuficiente:
  escolher uma quantização menor, reduzir a **Memória da conversa (contexto)** ou usar **Contexto comprimido**.
- **Está lento:** em computadores sem GPU os modelos grandes demoram; experimentar um modelo menor, reduzir o esforço
  para Baixo ou, com GPU NVIDIA, verificar se o motor é CUDA (Configurações › Desempenho › Trocar ou atualizar o
  motor…).
- **Não encontra o modelo (“Não encontro o arquivo…”):** clicar em **Procurar** ou, em Modelos, **Localizar…** ou
  **Pesquisar em uma pasta…**.
- **Não vê as imagens:** o modelo precisa de visão (projetor); ao adicioná-lo, marcar “Permitir que veja imagens”.
  Verificar Configurações › Agente e permissões › Enviar capturas e imagens ao modelo.
- **Não cria imagens ou falha ao criá-las:** instalar o gerador em Configurações › Imagens e verificar se “Permitir que
  o agente crie imagens” está marcado. Se faltar memória, escolher um tamanho menor ou FLUX.2 [klein] e fechar outros
  programas; os detalhes da última tentativa estão no arquivo `imagen.log` da pasta de dados.
- **Não consegue usar a internet ou o mouse:** revisar Configurações › Ferramentas (acesso à internet, controle do
  computador e a lista de ferramentas).
- **O Windows mostra “O Windows protegeu o computador”:** o instalador ainda não está assinado: Mais informações ›
  Executar assim mesmo. **macOS:** na primeira vez, clique com o botão direito no Jayth › Abrir.
- **O agente não deixa voltar a uma mensagem:** esperar que ele termine ou pará-lo; as mensagens já resumidas não podem
  ser rebobinadas (usar Nova conversa).
- **Uma aba do editor mostra ⚠:** não foi possível salvar (arquivo somente leitura ou pasta protegida); o motivo
  aparece ao passar o mouse sobre a aba.
