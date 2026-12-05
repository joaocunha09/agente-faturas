# Decisões técnicas

Cada decisão com alternativas reais fica aqui. As decisões não se apagam: se uma for revista, acrescenta-se uma nova que a substitui e indica-se qual.

Formato:
```
## D-00X: <título>
Data: AAAA-MM-DD
Contexto: <o problema>
Opções: <A, B, C>
Escolha: <qual>
Porquê: <razões e trade-offs>
```

---

## D-001: QR code antes do LLM
Data: 2026-11-23
Contexto: os campos fiscais de uma fatura podem ser lidos do QR code da AT ou por um modelo de linguagem que lê a imagem.
Opções: A) LLM para tudo; B) QR primeiro, LLM só para o que falta.
Escolha: B.
Porquê: o QR tem os campos fiscais estruturados (especificação da AT) e a leitura é determinística, grátis e testável. O LLM custa dinheiro, demora e pode errar. Só entra quando o QR falta ou é ilegível.

## D-002: núcleo puro
Data: 2026-11-23
Contexto: o pipeline precisa de ser testado e avaliado muitas vezes, e o destino dos dados muda entre a fase 1 (Supabase) e a fase 2 (Primavera).
Opções: A) pipeline que lê e escreve diretamente na base de dados; B) núcleo que recebe bytes e contexto e devolve um resultado, com a persistência à parte.
Escolha: B.
Porquê: testes rápidos e sem infraestrutura, avaliação (`scripts/avaliar.py`) que corre sem base de dados, e o destino dos dados troca-se sem tocar no núcleo. O custo é ter de passar o contexto explicitamente.

## D-003: alertas não são estados
Data: 2026-11-23
Contexto: uma fatura pode ter problemas (duplicado, IVA que não bate, NIF inválido) enquanto avança no processo.
Opções: A) um estado por problema; B) estados só para o processo e uma lista de alertas em cada fatura.
Escolha: B.
Porquê: uma fatura pode ter vários problemas ao mesmo tempo; misturá-los com o estado multiplicaria os estados e as transições. A severidade `bloqueante` dá o efeito de "parar" sem criar estados novos.

## D-004: `Decimal` para dinheiro
Data: 2026-11-23
Contexto: os valores das faturas são somados e comparados ao cêntimo.
Opções: A) `float`; B) `Decimal`; C) inteiros em cêntimos.
Escolha: B.
Porquê: `float` não representa valores como 0,1 com exatidão, e numa soma de faturas isso gera erros de cêntimos. Cêntimos inteiros também resolvem, mas obrigam a converter em cada entrada e saída; `Decimal` lê diretamente o texto do QR (`"12000.00"`) e o Pydantic suporta-o.

## D-005: taxas de IVA com vigência
Data: 2026-11-23
Contexto: a taxa de IVA depende do espaço fiscal (PT, PT-AC, PT-MA) e da data da fatura.
Opções: A) uma tabela fixa com as taxas atuais; B) períodos de vigência por espaço fiscal.
Escolha: B.
Porquê: o exemplo oficial da AT de 2019 usa 18 % nos Açores, e hoje são 16 %. Com taxas fixas, uma fatura antiga daria `IVA_NAO_BATE` sem razão.

## D-006: o frontend só fala com a API
Data: 2026-11-23
Contexto: o frontend podia ler e escrever diretamente na Supabase (com RLS) ou passar sempre pelo backend.
Opções: A) frontend com acesso direto às tabelas; B) Supabase no frontend só para o login, tudo o resto pela API.
Escolha: B.
Porquê: as regras de negócio (transições de estado, alertas bloqueantes) e as permissões ficam num único sítio, no backend, testadas em Python. O custo é escrever mais rotas na API.

## D-007: um ramo por sprint, commits com a referência da tarefa
Data: 2026-11-23
Contexto: o trabalho está organizado em sprints semanais e tarefas (`S1.1`, `S1.2`, ...). O histórico do Git deve mostrar essa divisão.
Opções: A) tudo no `main`; B) um ramo por sprint (`sprint-N`) com merge e tag no fim do sprint; C) um ramo e um pull request por tarefa, com issues e milestones no GitHub.
Escolha: B.
Porquê: o `main` só recebe sprints fechados, o que corresponde às demos de domingo; a tag `sprint-N` marca o estado de cada demo; o prefixo `S1.4:` permite `git log --grep "S1.4"`. A opção C mostra mais "processo" num portefólio, mas para uma pessoa sozinha é burocracia sem revisor. Pode ser adotada mais tarde sem mudar nada do que já existe.

## D-008: chaves novas da Supabase (publishable e secret)
Data: 2026-11-23
Contexto: o plano usava `SUPABASE_ANON_KEY` e `SUPABASE_SERVICE_ROLE_KEY`. A Supabase está a substituir estas chaves (JWT antigos) por chaves `sb_publishable_...` e `sb_secret_...`, e anuncia a retirada das antigas para o fim de 2026. Fonte: https://supabase.com/docs/guides/getting-started/migrating-to-new-api-keys
Opções: A) manter as chaves antigas; B) usar as chaves novas, mas manter os nomes antigos das variáveis; C) usar as chaves novas com nomes novos (`SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SECRET_KEY`).
Escolha: C.
Porquê: A deixaria de funcionar em pouco tempo. B funcionaria (as chaves novas são aceites onde se usavam as antigas), mas o nome da variável não corresponderia ao que o painel mostra. Com C, o nome diz o que lá está. A chave secreta continua a ignorar o RLS, por isso só existe no backend.


## D-009: `uv.lock` no repositório
Data: 2026-11-23
Contexto: o `pyproject.toml` só indica versões mínimas (`>=`). Sem mais nada, cada instalação pode trazer versões diferentes das dependências e das dependências delas.
Opções: A) só o `pyproject.toml`; B) `pyproject.toml` e `uv.lock` no repositório.
Escolha: B.
Porquê: o lockfile fixa a versão exata de todos os pacotes (66 neste momento), por isso o meu PC, os testes e o deploy no Render instalam o mesmo. A opção A faz sentido para uma biblioteca publicada no PyPI, que tem de funcionar com várias versões. Para uma aplicação, interessa ser reprodutível. 
Para atualizar dependências: `uv lock --upgrade`, correr os testes e fazer commit do lockfile.

## D-010: regras do ruff
Data: 2026-11-23
Contexto: o ruff faz o lint e a formatação. É preciso escolher que regras aplicar e o comprimento máximo da linha.
Opções: A) regras por defeito (`E4`, `E7`, `E9`, `F`); B) um conjunto escolhido: `E`, `W`, `F`, `I`, `UP`, `B`, `SIM`; C) `ALL`.
Escolha: B, com `line-length = 100`.
Porquê: A não ordena imports nem apanha bugs comuns (`B`). C ativa centenas de regras, muitas delas de opinião, e gera ruído para quem está a aprender. B cobre o estilo PEP 8, os erros reais, a ordem dos imports, a sintaxe moderna do Python 3.12, os bugs prováveis e as simplificações. Usamos 100 caracteres em vez de 88 porque os nomes em português são longos (`NIF_ADQUIRENTE_DIFERENTE`, `segundos_em_conferencia`).


## D-011: os modelos aceitam dados errados mas legíveis
Data: 2026-11-24
Contexto: uma fatura pode chegar com problemas (NIF com dígito errado, somas que não batem, tipo de documento não suportado). É preciso decidir se o modelo `DadosFatura` a rejeita ou a aceita.
Opções: A) validar as regras fiscais no próprio modelo e rejeitar a fatura; B) o modelo só garante tipos e formatos, e as regras fiscais geram alertas (S1.7).
Escolha: B.
Porquê: com A, as faturas com problemas desapareceriam, e são precisamente essas que a funcionária tem de ver. Com B, a fatura entra com o problema assinalado (`NIF_EMITENTE_INVALIDO`, `SOMA_NAO_BATE`). O modelo só rejeita o que não se consegue representar: um total `"abc"` ou a data 30 de fevereiro. Por isso, `tipo_documento` é texto e não um enum: uma nota de crédito tem de entrar para gerar `TIPO_NAO_SUPORTADO`.

## D-012: modelos estritos na estrutura
Data: 2026-11-24
Contexto: o pipeline preenche a fatura aos poucos (QR, regra, LLM, correção manual). Um nome de campo ou um código de alerta mal escrito pode passar despercebido.
Opções: A) a configuração por defeito do Pydantic (ignora campos desconhecidos, não valida atribuições, códigos de alerta como texto livre); B) `extra="forbid"`, `validate_assignment=True`, códigos de alerta num enum e `origem_campos` limitado aos campos que existem.
Escolha: B.
Porquê: com A, `DadosFatura(totl=...)` era ignorado em silêncio, `dados.total = "abc"` ficava guardado e um alerta `"NIF_ERRADO"` era criado sem ninguém o reconhecer. Com B, todos estes erros falham logo nos testes. O custo é ter de mudar o enum quando surgir um código de alerta novo, o que é desejável: obriga a atualizar a tabela do `CLAUDE.md`.


## D-013: o NIF é validado só pelo dígito de controlo
Data: 2026-11-24
Contexto: os NIF portugueses começam por dígitos com significado (pessoas singulares, coletivas, casos especiais). Só o módulo 11 aceita, por exemplo, `000000000`.
Opções: A) só o dígito de controlo (módulo 11); B) o dígito de controlo e uma lista de primeiros dígitos permitidos.
Escolha: A.
Porquê: o `REGRAS_AT.md` só tem fonte para o algoritmo do módulo 11, e não temos fonte oficial para a lista de prefixos. Uma lista mal feita rejeitaria NIF reais. O resultado é só um alerta `aviso` (`NIF_EMITENTE_INVALIDO`), por isso um falso negativo raro custa pouco. A limitação está fixada num teste (`000000000` passa). Se aparecer a lista oficial com fonte, acrescenta-se a regra.


## D-014: parser do QR estrito
Data: 2026-11-24
Contexto: o texto do QR pode vir com problemas: um código desconhecido, um campo repetido, uma base sem o IVA correspondente, um valor como `NaN`.
Opções: A) tolerante: ignorar o que não se percebe e aproveitar o resto; B) estrito: qualquer desvio da especificação da AT lança `QRInvalido`.
Escolha: B.
Porquê: há um plano B (o LLM lê a imagem quando o QR falha), por isso um erro não perde a fatura. Um QR meio lido ficaria com origem `qr`, que o sistema trata como a fonte mais fiável, e isso é pior do que não o usar. Exceção deliberada: os valores monetários aceitam qualquer número de casas decimais (`12000.0`), porque o valor não é ambíguo; mas recusam `NaN`, `Infinity`, `1e3`, negativos e vírgulas, que o `Decimal` do Python aceitaria.


## D-015: `CONFIG_DIR` relativo à raiz do repositório
Data: 2026-11-27
Contexto: os comandos correm a partir de `backend/`, mas a configuração está em `config/`, na raiz. Com `CONFIG_DIR=config`, um caminho relativo à pasta atual apontaria para `backend/config`.
Opções: A) resolver os caminhos relativos a partir da raiz do repositório, calculada a partir de `configuracao.py`; B) `CONFIG_DIR=../config`, relativo à pasta atual.
Escolha: A. Um caminho absoluto usa-se tal como está; vazio dá `config`.
Porquê: com B, o resultado depende da pasta onde o comando corre: o pytest lançado pelo VS Code a partir da raiz procuraria fora do projeto. Com A, `config` e `config/empresa_real` (PLANO, fase 2) significam sempre o mesmo. Limitação: só funciona com o pacote instalado em modo editável (o que o `uv sync` faz). Se um dia for instalado como *wheel*, usar um `CONFIG_DIR` absoluto.

## D-016: o núcleo recebe a tabela de IVA, não lê o YAML
Data: 2026-11-27
Contexto: as taxas estão em `config/iva.yaml`, e alguém tem de ler o ficheiro.
Opções: A) `nucleo/iva.py` lê o YAML quando é importado; B) `configuracao.py`, fora do núcleo, lê o YAML e constrói uma `TabelaIVA`, que o núcleo recebe.
Escolha: B.
Porquê: o núcleo é puro (D-002) e recebe as taxas no contexto. Com A, o núcleo dependeria de um ficheiro e da pasta atual, e os testes não conseguiriam usar tabelas próprias. Com B, os testes constroem tabelas pequenas no próprio código, e a fase 2 pode carregar outra configuração sem tocar no núcleo.

## D-017: períodos de IVA só com `desde`
Data: 2026-11-27
Contexto: o plano previa períodos com `desde` e `ate` opcional.
Opções: A) `desde` e `ate`; B) só `desde`: cada período acaba no dia anterior ao `desde` do seguinte.
Escolha: B.
Porquê: com A, é possível escrever períodos sobrepostos, buracos entre períodos, um `ate` cujo significado é ambíguo (conta ou não o próprio dia?) ou esquecer de fechar o período antigo ao acrescentar um novo. Cada um destes erros precisaria de validação e de testes. Com B, nenhum deles se consegue escrever. A não traz nenhuma vantagem, porque uma taxa de IVA nunca acaba sem ser substituída por outra; uma medida temporária são dois períodos. Um `ate` escrito por engano é recusado (`extra="forbid"`).

## D-018: o primeiro período começa na data mais antiga com fonte
Data: 2026-11-27
Contexto: o `REGRAS_AT.md` não tem fonte para a data de início das taxas anteriores às mudanças de 2021 (Açores) e 2024 (Madeira), nem para as taxas do Continente antes de 2026. A data mais antiga com fonte é a do exemplo oficial da AT: 2019-12-31.
Opções: A) começar em 2019-12-31 e dar erro (`SemTaxaIVA`) antes disso; B) procurar agora as datas reais.
Escolha: A.
Porquê: com A, uma data errada é impossível: antes de 2019-12-31 o sistema diz que não sabe, em vez de dar uma taxa que pode estar errada. B só ajudaria faturas anteriores a 2020, que este projeto não tem, e uma fonte fraca poria no YAML uma data errada com ar de verificada. A S1.7 tem de tratar o `SemTaxaIVA` com um aviso, para que o IVA dessas faturas não passe sem verificação. Se aparecerem fontes oficiais para as datas, muda-se o `desde`.


## D-019: a data de hoje é um argumento das validações
Data: 2026-12-02
Contexto: o alerta `DATA_FUTURA` compara a data da fatura com a data de hoje.
Opções: A) `date.today()` dentro das validações; B) guardar a data no `Contexto`; C) `validar(dados, contexto, hoje)`, e o pipeline passa `date.today()`.
Escolha: C.
Porquê: com A, o núcleo deixa de ser puro (lê o relógio) e os testes dependem do dia em que correm. Com B, a API carrega o contexto uma vez e corre durante dias, e a data ficaria desatualizada. C é a mesma ideia do `rng` injetado no gerador de NIF (S1.4): o que muda de fora entra como argumento.

## D-020: a severidade de um alerta é definida pelo código
Data: 2026-12-02
Contexto: cada código de alerta tem uma severidade na tabela do `CLAUDE.md`. Os alertas são criados em vários módulos (validações, duplicados, fornecedores, e-Fatura).
Opções: A) quem cria o alerta escolhe a severidade; B) uma tabela única `SEVERIDADE` em `modelos.py`, `Alerta.novo(codigo, mensagem)` e um `Alerta` que recusa uma severidade diferente da do código.
Escolha: B.
Porquê: com A, um `DUPLICADO` criado como `aviso` deixaria de bloquear a conferência sem ninguém dar por isso. Com B, a severidade está num só sítio, e um teste compara essa tabela com a do `CLAUDE.md`, escrita à mão.

## D-021: um alerta por problema
Data: 2026-12-02
Contexto: uma fatura pode ter o mesmo problema várias vezes (duas linhas de IVA erradas; as duas somas erradas).
Opções: A) um alerta por código, com tudo numa só mensagem; B) um alerta por problema, cada um com a sua mensagem, por uma ordem fixa.
Escolha: B.
Porquê: cada mensagem diz exatamente onde está o problema e qual era o valor esperado ("PT-AC normal: IVA 16.50, esperado 16.00"), o que é mais fácil de ler e de conferir. Consequência: os `alertas_esperados` do gabarito (S1.8) podem repetir códigos.

## D-022: `IVA_NAO_VERIFICADO` quando não há taxa
Data: 2026-12-02
Contexto: a `TabelaIVA` dá `SemTaxaIVA` para espaços fiscais de outros países e para datas anteriores ao primeiro período (D-018). Também não se sabe a taxa de uma fatura sem data.
Opções: A) um código novo, `IVA_NAO_VERIFICADO` (aviso); B) reutilizar `IVA_NAO_BATE`; C) não gerar alerta.
Escolha: A.
Porquê: B seria falso, porque o IVA pode estar certo: só não foi verificado, e a funcionária ia procurar um erro que talvez não exista. C deixaria o IVA passar sem verificação e sem ninguém saber, que é o que a D-018 quer evitar. O custo de A é mudar o enum e a tabela do `CLAUDE.md`, que é o que a D-012 pede quando aparece um código novo.

## D-023: campos em falta não geram alertas, com três exceções
Data: 2026-12-02
Contexto: uma fatura lida pelo LLM pode vir com campos vazios, que o ecrã de conferência mostra em branco.
Opções: A) cada regra só corre se tiver os dados de que precisa; B) cada regra trata um campo em falta como uma falha.
Escolha: A, com três exceções, em que a falta é o próprio problema: sem NIF do adquirente, `NIF_ADQUIRENTE_DIFERENTE` (bloqueante: sem ele não se prova que a fatura é da empresa, art. 19.º do CIVA); sem ATCUD, `ATCUD_FORMATO` (obrigatório em todas as faturas); linhas de IVA sem data, `IVA_NAO_VERIFICADO`.
Porquê: com B, uma fatura só com a data por ler teria também `DATA_FUTURA` e outros alertas sem sentido, e a lista enchia-se de ruído. As exceções são os campos cuja falta tem consequências fiscais.

## D-024: o campo `E` do QR não gera alerta
Data: 2026-12-02
Contexto: o campo `E` do QR é o estado do documento (`A` = anulado). Hoje fica só no `qr_bruto` (S1.5).
Opções: A) não gerar alerta; B) um campo `estado_documento` em `DadosFatura` e um alerta `DOCUMENTO_ANULADO`.
Escolha: A.
Porquê: o QR é impresso quando a fatura é emitida, por isso traz quase sempre `E:N`. Uma fatura anulada depois continua com o QR antigo. B custa um campo e um código para um caso raro e não apanha o caso que importa, a anulação depois da emissão. Esse caso fica para o cruzamento com o e-Fatura (S4.3), se o CSV trouxer a situação do documento.


## D-025: o gerador de faturas fica num módulo do pacote
Data: 2026-12-03
Contexto: o plano previa `scripts/gerar_faturas.py`, e os testes têm de importar o gerador.
Opções: A) tudo no script; B) o código em `agente_faturas/sintetico/`, e o script só lê os argumentos e chama o módulo.
Escolha: B.
Porquê: `scripts/` não é um pacote, e importá-lo nos testes obrigaria a mexer no `sys.path`. Fica fora de `nucleo/` porque não faz parte do processamento das faturas: é uma ferramenta de avaliação e escreve ficheiros.

## D-026: os alertas esperados vêm do roteiro do gerador
Data: 2026-12-03
Contexto: cada documento gerado tem uma lista de `alertas_esperados` no gabarito.
Opções: A) calcular a lista chamando `validar()`; B) escrevê-la a partir da intenção de cada caso (`ROTEIRO`): um NIF de adquirente errado dá `NIF_ADQUIRENTE_DIFERENTE`, uma NC dá `TIPO_NAO_SUPORTADO`, e assim por diante.
Escolha: B.
Porquê: com A, o teste "as validações dão os alertas esperados" seria circular e passaria sempre, mesmo com um erro no gerador ou nas validações. Com B, o gerador e as validações verificam-se um ao outro.

## D-027: os documentos gerados e o gabarito entram no repositório
Data: 2026-12-03
Contexto: o gerador é reprodutível (`--seed 42`), por isso os ficheiros podiam ser gerados de novo sempre que fossem precisos.
Opções: A) ignorá-los no Git e gerá-los quando forem precisos; B) fazer commit de `eval/faturas/` e de `eval/gabarito.jsonl`.
Escolha: B.
Porquê: o conjunto de avaliação fica congelado. Uma versão nova do reportlab, do Pillow ou do OpenCV pode mudar os bytes dos ficheiros, e a avaliação deixaria de comparar com os mesmos documentos. Também ficam visíveis no GitHub para quem visita o portefólio. O custo são alguns MB de ficheiros falsos no repositório.

## D-028: o formato da configuração do hotel
Data: 2026-12-03
Contexto: `config/fornecedores.yaml` tem os 10 fornecedores conhecidos, e o gerador precisa de produtos para cada um.
Opções: A) uma lista de fornecedores com um campo `nif`, e os produtos de cada um no YAML; B) um dicionário indexado pelo NIF (entre aspas), como diz o `CLAUDE.md`, e os produtos num catálogo por centro de custo dentro do gerador.
Escolha: B.
Porquê: a procura do fornecedor pelo NIF (S2.3) passa a ser direta, e o ficheiro fica igual ao que a empresa real terá na fase 2, sem campos que só servem o gerador. Um NIF sem aspas seria lido como número e é recusado (há um teste). Limitação: o PyYAML aceita uma chave repetida sem avisar e fica com a última; com 10 fornecedores escritos à mão, o risco é pequeno. Os NIF foram gerados uma vez, com uma semente fixa, e ficam escritos no YAML.

## D-029: QR vetorial do reportlab e PDF invariante
Data: 2026-12-03
Contexto: os PDF precisam de um QR conforme a AT (correção de erros M, pelo menos 30 mm) e têm de ter os mesmos bytes em cada geração.
Opções: A) gerar uma imagem PNG com a biblioteca `qrcode` e colá-la no PDF; B) o widget de QR do reportlab, desenhado em vetor.
Escolha: B, com o `Canvas(invariant=True)`.
Porquê: é um passo a menos, e o QR fica nítido a qualquer escala. Um teste lê cada QR com o zxing e confirma o nível M e os 30 mm. O `invariant=True` tira do PDF a data de criação e o identificador aleatório, sem os quais o SHA-256 mudava em cada geração. A dependência `qrcode` deixa de ser usada: decidir na revisão do sprint.

## D-030: o IVA das faturas sintéticas é arredondado por linha de produto
Data: 2026-12-03
Contexto: o IVA de um grupo (espaço fiscal + escalão) pode calcular-se de uma vez ou produto a produto.
Opções: A) arredondar uma vez por grupo, e as contas batem ao cêntimo; B) arredondar o IVA de cada produto e depois somar, como fazem os programas de faturação.
Escolha: B.
Porquê: ficam diferenças de cêntimos entre o IVA e `base × taxa` (no máximo 8 × 0,005 = 0,04 €), como nas faturas reais. Isso põe à prova a tolerância de 0,05 € da S1.7 sem gerar falsos alertas. Há um teste que confirma que existem diferenças e que nenhuma passa a tolerância.


## D-031: as fotografias são verificadas com o zxing no próprio gerador
Data: 2026-12-04
Contexto: cada `foto_qr` tem de ter um QR legível e cada `foto_desfocada` não. Os mesmos parâmetros de distorção podem resultar numa página e falhar noutra.
Opções: A) parâmetros fixos, confiando que resultam; B) o gerador lê cada fotografia com o zxing e tenta níveis por uma ordem fixa: cada vez menos distorção até o QR se ler (`foto_qr`), cada vez mais desfocagem até deixar de se ler (`foto_desfocada`). Se nenhum nível servir, dá erro.
Escolha: B.
Porquê: com A, uma `foto_qr` ilegível estragaria a avaliação da S3 sem ninguém dar por isso, e o sistema seria penalizado por um ficheiro que não cumpre a sua categoria. Com B, a categoria de cada ficheiro é garantida, e o resultado continua reprodutível, porque as tentativas seguem uma ordem fixa com a mesma semente. A `foto_desfocada` usa o menor nível que chega, para o texto continuar legível pelo LLM. Custo: gerar os 40 ficheiros demora cerca de 10 s.


## D-032: o formato do ficheiro vê-se pelo conteúdo
Data: 2026-12-04
Contexto: `paginas_para_imagens` tem de saber se recebeu um PDF ou uma imagem. O plano previa um argumento `tipo` (o tipo MIME declarado).
Opções: A) usar o tipo declarado por quem envia; B) olhar para os primeiros bytes (`%PDF-`, `FF D8 FF`, `89 PNG`).
Escolha: B. Outro formato qualquer dá `FormatoNaoSuportado`.
Porquê: o tipo declarado pode estar errado (um anexo `.pdf` que é uma fotografia, um tipo MIME genérico); o conteúdo não. É também um argumento a menos para se enganar. A API (S2.9) continua a validar o tipo no upload, para recusar cedo o que não é fatura.

## D-033: o pré-processamento do QR é escolhido com dados
Data: 2026-12-04
Contexto: o plano previa, quando a leitura direta falha, passar a imagem a preto e branco (limiar adaptativo) e ampliá-la 2×. Medi essa receita em fotografias estragadas de propósito (menos resolução, menos contraste).
Opções: A) a receita do plano; B) uma lista de variantes, cada uma justificada por um caso medido: direto, depois ampliar 2× (interpolação cúbica) e só então o limiar adaptativo, e por fim CLAHE (contraste local).
Escolha: B.
Porquê: a receita do plano não leu nenhum dos casos e, com pouco contraste, estragou uma leitura que funcionava. A ordem importa: ampliar antes do limiar lê uma fotografia a 40 % da resolução; o limiar antes da ampliação não. O CLAHE lê uma fotografia com 8 % do contraste, que mais nada lê. Uma variante "só ampliar" foi retirada, porque a seguinte resolve tudo o que ela resolvia. Cada variante tem um teste que confirma primeiro que a leitura direta falha. Nenhuma variante lê os PDF sem QR nem as fotografias desfocadas do `eval/`.

## D-034: hook de pre-commit guardado no repositório
Data: 2026-12-05
Contexto: dois commits do Sprint 1 (S1.8, parte 2, e S1.9) chegaram ao ramo sem o lint limpo, e só se deu por isso na revisão do sprint.
Opções: A) correr os comandos à mão antes de cada commit; B) um hook local em `.git/hooks`, que não vai para o repositório; C) a ferramenta `pre-commit`, com a sua própria configuração; D) um hook em `.githooks/`, guardado no repositório e ativado com `git config core.hooksPath .githooks`.
Escolha: D.
Porquê: A já falhou duas vezes. B perde-se ao clonar o repositório. C é a solução habitual em equipas, mas acrescenta uma ferramenta só para correr três comandos. D fica no repositório, é um script de poucas linhas e só precisa de um comando por clone (está no `CLAUDE.md`). Corre o `ruff` e os testes rápidos (cerca de 6 s); os lentos, que geram os ficheiros de `eval/`, ficam de fora com a marca `lento`. Limitação: verifica os ficheiros como estão na pasta, e não só o que está no stage. Numa emergência, salta-se com `--no-verify`.

## D-035: o ramo de cada sprint apaga-se depois do merge
Data: 2026-12-05
Contexto: a D-007 dá o mesmo nome ao ramo e à tag de cada sprint (`sprint-1`). Com os dois a existir, o Git avisa que o nome é ambíguo, e os comandos escolhem cada um uma coisa: o `git log sprint-1` usa a tag e o `git checkout sprint-1` usa o ramo.
Opções: A) dar outro nome às tags (por exemplo, `sprint-1-fim`); B) apagar o ramo do sprint depois do merge para o `main`.
Escolha: B.
Porquê: depois do merge, o ramo já não tem nada que o `main` não tenha, e a tag marca exatamente o fim do sprint. Os nomes da D-007 mantêm-se, e o histórico de cada sprint continua visível no `main` (o merge é feito com `--no-ff`).

## D-036: reescrever o histórico para retirar referências alheias ao projeto
Data: 2026-12-05
Contexto: o `PLANO.md` tinha, desde o primeiro commit, uma secção que não pertencia ao projeto, com referências a entidades externas. Retirá-la do ficheiro não a tira dos commits antigos, que estão no GitHub.
Opções: A) retirá-la só do ficheiro; B) reescrever o histórico com o `git filter-repo` e fazer um force push.
Escolha: B, antes do merge para o `main` e da primeira tag.
Porquê: o repositório é a montra do projeto, e qualquer pessoa pode abrir as versões antigas de um ficheiro. A reescrita muda o identificador de todos os commits, o que obrigaria a avisar quem tivesse clonado o repositório; como sou o único a usá-lo e ainda não há tags, este é o momento mais barato. O resultado foi verificado num ensaio: as mensagens, os autores, as datas e todos os outros ficheiros ficaram iguais em todos os commits. Limitação: o GitHub pode manter os commits antigos acessíveis por link direto durante algum tempo.
