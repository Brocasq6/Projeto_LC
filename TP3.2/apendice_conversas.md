# Apêndice — registos de orientação do projeto (Nelson)

Este ficheiro guarda as transcrições de apoio usadas durante a elaboração. A documentação técnica e os resultados finais estão em `raiz_quadrada.py`; os testes estão em `test_raiz_quadrada.py`.

## Declaração de uso de LLMs

Ferramenta usada: **Claude**. Os registos abaixo vêm da conversa de apoio ao trabalho. O trabalho é individual, por isso este é o único apêndice e a numeração começa no Registo 1. A tabela da secção 12 de `raiz_quadrada.py` indica, para cada função, o registo correspondente e o contributo do LLM (guia, revisão ou código escrito pelo LLM).


## Registo 1

### Registo de apoio — estrutura do projeto

    **Prompt (Claude):**

    > (enviados antes deste prompt: o enunciado do Exercício 2 e os ficheiros ficha11.ipynb, CHC.ipynb e automato_celular.py)
    >
    > De acordo com o enunciado enviado e utilizando metodos semelhantes aos utilizados nas fichas resolvidas que enviei, faz me o seguinte:
    > Gera-me a estrutura do projeto, SEM SOLUÇÕES, em Marimo, com estas regras:
    >
    > 1. Um notebook principal raiz_quadrada.py, organizado por secções numeradas como no automato_celular.py:
    >    - Descrição do problema e abordagem;
    >    - Escolhas (ferramentas e decisões de modelação a justificar);
    >    - uma secção por ponto do enunciado (CFA e wp; CHCs orientadas às pré-condições; CHCs orientadas às pós-condições; Spacer em BitVec e em Int com os limites encontrados; maior B em função de w, seguro para B e inseguro para B+1; terminação com função de ranking ou look-aheads);
    >    - Resultados (tabela gerada a partir das execuções);
    >    - Conclusão;
    >    - Uso de ferramentas LLM, com uma tabela "função | registo | contributo" e uma secção "Diferenças entre a conversa e o código final";
    >    - uma célula final que mostra o ficheiro apendice_conversas.md.
    > 2. Em cada secção, um texto curto em mo.md a dizer o que se pretende e o que falta justificar, e as funções necessárias apenas com assinatura, docstring e raise NotImplementedError("TODO").
    > 3. Parâmetros no app.setup (por exemplo W, B, SOLVER, profundidade máxima) e dependências no cabeçalho do script (marimo, pysmt, z3-solver).
    > 4. Separar bem o código genérico (reutilizável, como o solve_horn e o vc_gen do CHC.ipynb) do código específico deste programa.
    > 5. Um notebook de testes test_raiz_quadrada.py, com unittest, uma tabela a explicar o que cada teste verifica e todos os testes marcados com skipTest("TODO").
    > 6. Um ficheiro apendice_conversas.md com o cabeçalho e a declaração de uso de LLMs, pronto a receber os registos (Registo 1, Registo 2, ...), no mesmo formato do apêndice do trabalho anterior. O trabalho é individual, por isso há um só apêndice.
    >
    > Antes de gerares, diz-me se alguma parte do enunciado é ambígua e que decisão tomaste. No fim, explica numa lista curta a organização que propões.

    **Resposta do LLM:**

    ---

    *(O LLM gerou os três ficheiros do projeto, sem soluções:)*

    - **`raiz_quadrada.py`**, com 13 secções:
      1. descrição;
      2. escolhas, numa tabela de decisões a justificar;
      3. código genérico;
      4. CFA e wp;
      5. e 6. CHCs orientadas às pré- e às pós-condições;
      7. Spacer em BitVec e em Int;
      8. maior B;
      9. terminação;
      10. resultados;
      11. conclusão;
      12. uso de LLMs;
      13. apêndice.
    - **Parâmetros no `app.setup`:** `W`, `W_EXPERIENCIAS`, `B` (provisório), `DOMINIOS`, `SISTEMAS`, `SOLVER`, `SPACER_TIMEOUT_MS`, `MAX_UNFOLD`, `K_MAX` e `LOCAIS`.
    - **Bibliotecas:** pySMT para o wp iterativo, como na ficha 11, e z3 para as CHCs e o Spacer, como no CHC.ipynb.
    - **CFA:** os locais são `system`, `loop`, `body`, `soma`, `stop` e `error`, com a atribuição a `r` e `t` separada da soma `s + t`, para a guarda de overflow ficar num local próprio.
    - **Funções por implementar**, com assinatura e docstring:
      - genéricas: `solve_horn`, `vc_gen`, `valido`, `iterar_transformador`, `chc_para_texto` e `tabela`;
      - do CFA e do wp: `ops_dominio`, `declarar_estado`, `transicoes`, `desenhar_cfa`, `wp_loop`, `system_k` e `detetar_inseguro`;
      - das CHCs: `chc_pre`, `chc_pos`, `correr_spacer` e `experiencias_spacer`;
      - do maior B: `executar_concreto`, `menor_input_com_erro`, `b_maximo`, `invariante`, `provar_seguro`, `provar_seguro_para_todo_w`, `provar_inseguro` e `verificar_assert`;
      - da terminação: `funcao_ranking`, `chc_ranking`, `termina_lookahead` e `lookahead_minimo`;
      - dos resultados: `resumir_resultados`.
    - **Células de resultados** que mostram uma mensagem enquanto as funções não estão feitas, e um botão para as experiências do Spacer.
    - **`test_raiz_quadrada.py`**, com 23 testes em 8 classes (genérico, simulador, CFA, wp, CHC, B, terminação e resultados), todos em `skipTest("TODO")`, e uma tabela a explicar o que cada um verifica.
    - **`apendice_conversas.md`**, com o cabeçalho, a declaração de uso de LLMs e o modelo dos registos.


## Registo 2

### Registo de apoio — guia para `valido`, `solve_horn` e `vc_gen` (secção 3)

    **Prompt (Claude):**

    > Começa por explica de que forma devo fazer as funções  valido, solve_horn e vc_gen

    **Resposta do LLM:**

    ---

    *(O LLM deu um guia passo a passo, sem código:)*

    - **Ordem:** primeiro `valido`, a mais simples, depois `solve_horn` e por fim `vc_gen`, que se testa em conjunto com `solve_horn`. As três usam só o z3.
    - **`valido`:**
      - uma fórmula é válida quando a sua negação não tem solução;
      - criar um `z3.Solver()` com timeout, acrescentar `z3.Not(formula)` e fazer `check()`;
      - `unsat` devolve `(True, None)`, `sat` devolve `(False, modelo)` (o modelo é um contra-exemplo), e `unknown` devolve `(None, None)`;
      - cuidados: as variáveis livres ficam quantificadas universalmente; comparar resultados com `==`, porque não podem ser chaves de dicionário; devolver o modelo dentro da função.
    - **`solve_horn`:**
      - é o `solve_horn` do CHC.ipynb com timeout, tempo medido e sem limite de profundidade por omissão;
      - usar `z3.SolverFor('HORN')` com o motor `spacer`;
      - desligar `xform.inline_eager`, `xform.inline_linear` e `xform.slice`, para o z3 não fundir os predicados dos vários locais;
      - aplicar `spacer.max_level` só se `max_unfold > 0`;
      - devolver `(resultado, modelo, tempo)`, com modelo só em `sat`.
    - **Leitura do Spacer:** `sat` significa que existem predicados que satisfazem todas as cláusulas, ou seja, que o sistema é seguro; `unsat` significa inseguro. O invariante lê-se com `modelo.eval(...)`. Não é preciso ativar `proof=True`; se fosse, teria de ser no `app.setup`.
    - **`vc_gen`:**
      - escreve as três condições do princípio de indução com um predicado desconhecido `Inv`, declarado com `z3.Function('Inv', *sig, z3.BoolSort())`;
      - initiation (`init` implica `Inv(pre)`), induction (`Inv(pre)` e `trans` implicam `Inv(post)`) e safety (`Inv(pre)` e `bad` implicam `False`), todas quantificadas sobre as variáveis pré e pós;
      - recebe as peças soltas em vez de um objeto `Ts`, e devolve as cláusulas e `Inv(*pre_vars)`;
      - serve para sistemas com um local, como na terminação; as secções 5 e 6 precisam de um predicado por local, em funções próprias.
    - **Teste das duas funções juntas:** o `ts0` do CHC.ipynb tem de dar `sat` com `x >= 10` como estado mau e `unsat` com `x >= 4`.


## Registo 3

### Registo de apoio — revisão de `valido`, `solve_horn` e `vc_gen` e guia para `iterar_transformador`, `chc_para_texto` e `tabela`

    **Prompt (Claude):**

    > (código de `valido`, `vc_gen` e `solve_horn`)
    >
    > Aqui estão as funções, verifica se está certo e indica como devo fazer as funções iterar_transformador, chc_para_texto e tabela

    **Resposta do LLM:**

    ---

    *(O LLM reviu o código e deu um guia passo a passo, sem código:)*

    - **Revisão:** as três funções estão de acordo com o guia do Registo 2. Na tabela de uso de LLMs ficam com «Guia e revisão do LLM».
    - **`iterar_transformador`:**
      - é o ciclo da `ex1_safety` da ficha 11, mas genérico: recebe o passo como uma função Python;
      - começa uma lista com `inicial`, aplica `k` vezes o transformador ao último elemento, simplifica com `simplify` e devolve os $k+1$ elementos;
      - a substituição faz-se com `formula.substitute({...})`, que é simultânea;
      - cuidados: não parar antes de `k`; o teste de ponto fixo pode ser sintático (`==`) ou lógico, com o solver; as fórmulas crescem a cada passo, e é para isso que serve o `simplify` e o `K_MAX`;
      - na secção 4, `wp_loop` pode ser só uma chamada a esta função, com `False` como valor inicial.
    - **`chc_para_texto`:** é o `chc_to_txt` do CHC.ipynb: converte cada cláusula com `str` e junta-as com uma linha em branco entre elas. Não ligar `z3.set_html_mode(True)`, que produz HTML ilegível num bloco de código.
    - **`tabela`:**
      - devolve `mo.md("_Sem resultados._")` se a lista estiver vazia;
      - se `colunas` vier preenchido, constrói cada linha só com essas chaves, com `linha.get(c)`;
      - converte para texto tudo o que não seja `int`, `float`, `bool`, `str` ou `None`, porque um `z3.sat` passado tal como está aparece como `{"r": 1}`;
      - cria a tabela com `mo.ui.table(linhas, pagination=False, selection=None)`.


## Registo 4

### Registo de apoio — revisão do resto da secção 3 e guia para `ops_dominio` e `declarar_estado` (secção 4)

    **Prompt (Claude):**

    > (código de `tabela`, `chc_para_texto` e `iterar_transformador`)
    >
    > verifica se está certo e diz me qual deve ser a proxima secção a ser feito e começa por explicar as primeiras funções que lhe pertencem

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu um guia passo a passo, sem código:)*

    - **Revisão:** as três funções estão corretas. A `tabela` respeita a ordem das colunas, mostra `sat` e `(1, 2)` como texto e trata a lista vazia, e o `iterar_transformador` reproduz os resultados da ficha 11 ($x = 5$ seguro, $x = 17$ inseguro). Único reparo: a docstring de `chc_para_texto` deve dizer «cláusulas separadas por uma linha em branco». O código genérico da secção 3 fica completo.
    - **Próxima secção:** a 4 (CFA e wp), pela ordem `ops_dominio`, `declarar_estado` e `transicoes`; depois `desenhar_cfa`; e por fim `wp_loop`, `system_k` e `detetar_inseguro`. O texto do `mo.md` fica mais fácil depois de `transicoes`. A `executar_concreto` (secção 8) pode ser feita cedo, para testar as transições.
    - **`ops_dominio`:**
      - junta num dicionário tudo o que muda entre pySMT/z3 e BitVec/Int: tipo, constantes, comparações, soma, overflow e restrição do input;
      - overflow em BitVec: a soma modular fica menor do que a primeira parcela; em Int: $a + b \ge 2^w$;
      - input em BitVec: verdadeiro se $b \ge 2^w$, senão `n < b` sem sinal;
      - cuidados: em z3, `<=` e `<` sobre BitVec são **com sinal** (usar `z3.ULE`/`z3.ULT`); uma constante que não cabe em $w$ bits dá 0 no z3 e erro no pySMT, por isso o caso $b \ge 2^w$ é tratado antes; faltam os imports `GE` e `Bool` no `app.setup`.
    - **`declarar_estado`:**
      - cria as variáveis $n, r, s, t$ com o tipo de `ops_dominio`, com o sufixo no nome (por exemplo `'` para o estado seguinte);
      - em pySMT, o nome tem de incluir o domínio e o $w$, porque o pySMT não aceita o mesmo nome com tipos diferentes; em z3, os nomes podem ficar simples;
      - a ordem tem de ser sempre `n, r, s, t`, porque os predicados das secções 5 e 6 recebem os argumentos por posição.
    - **A seguir:** o guia de `transicoes`, onde entram as decisões da secção 2 sobre o `t` que conta no overflow e sobre os locais `body` e `soma`.


## Registo 5

### Registo de apoio — revisão de `ops_dominio`, `declarar_estado` e `transicoes` e guia para o resto da secção 4

    **Prompt (Claude):**

    > (código de `ops_dominio`, `declarar_estado` e `transicoes`)
    >
    > Aqui está o codigo das 3 funções, reve-as e indica a estrutura que devo utilizar para as restantes funções desta secção

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu a estrutura do resto da secção, sem código:)*

    - **Revisão:** as três funções estão corretas. Testadas com $w = 4$ nas quatro combinações (z3/pySMT × bv/int) e com B = 9, 10 e 16: em 1004 passos concretos, cada passo satisfaz a aresta certa e nenhuma outra do mesmo local; $n = B$ é rejeitado; os dois domínios convivem no pySMT; uma combinação inválida dá `ValueError`. Juntar `"igual"`, `"e"`, `"nao"` e `"verdade"` ao `ops` é uma boa ideia. Falta confirmar os imports `Bool` e `GE`.
    - **Sugestão de modelação:** em `("system", "loop")`, o `n` já vem escolhido no estado de `system`. Seria mais fiel ao «havoc + guarda» da secção 2 não ligar $n'$ a $n$ e pôr a guarda em `x1["n"]`. O resultado é o mesmo; a escolha deve ser justificada na secção 2.
    - **Estrutura do resto da secção:** `desenhar_cfa`, uma função nova `transformador_loop`, `wp_loop`, `system_k` e `detetar_inseguro`.
    - **`desenhar_cfa`:** um `mo.mermaid` do tipo `graph LR`, com os seis locais (`stop` e `error` como círculos, `error` a vermelho) e uma aresta por chave de `transicoes`, com o rótulo entre aspas. Testar que as arestas desenhadas coincidem com as chaves de `transicoes`.
    - **`transformador_loop` (nova):**
      - devolve a função $L \mapsto L'$ que faz um desdobramento das definições recursivas, em pySMT;
      - `soma`: (overflow → erro) ∧ (sem overflow → $L\{s / s+t\}$); `body`: `soma` com $r$ e $t$ substituídos ao mesmo tempo; `loop`: ($s \le n$ → `body`) ∧ ($n < s$ → `stop`);
      - não usa `transicoes`, porque o wp de uma atribuição é uma substituição; usar as relações obrigaria a quantificar o estado seguinte, com fórmulas maiores. O `test_transicoes_vs_simulador` garante que as duas versões descrevem o mesmo programa.
    - **`wp_loop`:** aplica `iterar_transformador` a partir de `Bool(False)`, a aproximação que ainda não conhece nenhum estado, e devolve o último elemento.
    - **`system_k`:** substitui $r, s, t$ por 0, 1, 1 e junta a restrição do input. A satisfazibilidade é o $\exists n$ de sp.
    - **`detetar_inseguro`:** calcula as aproximações uma só vez, com erro ≡ True e stop ≡ False, e testa $k = 1, \dots,$ `k_max` com o solver, devolvendo o primeiro $k$ satisfazível e o $n$ correspondente. Como as aproximações só crescem, esse $k$ é o mínimo. «Não detetado até `k_max`» não quer dizer seguro.
    - **Testes:** `transformador_loop` merece um teste próprio: um desdobramento a partir de `False` dá exatamente os estados que fazem overflow na primeira passagem pelo corpo.


## Registo 6

### Registo de apoio — revisão do resto da secção 4 e guia para `chc_pre` (secção 5)

    **Prompt (Claude):**

    > (código de `desenhar_cfa`, `transformador_loop`, `wp_loop`, `system_k` e `detetar_inseguro`)
    >
    > reve as funções e explica a estrutura a usar as funções da proxima secção

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu a estrutura da secção 5, sem código:)*

    - **Revisão:** as funções estão corretas. Para $w \in \{2, 4, 6\}$, nos dois domínios e para todos os $B$ de 1 a $2^w$, `detetar_inseguro` coincide com a força bruta do simulador: diz «inseguro» exatamente quando algum $n < B$ dá erro, o $n$ devolvido dá mesmo erro, e o $k$ é o mínimo. $\mathsf{loop}_k$ contém os estados que dão overflow até à $k$-ésima passagem pelo corpo, o que já pode ir para o texto da secção 4. `system_k` com erro ≡ False e stop ≡ True é satisfazível, o que serve para a secção 9.2.
    - **Pormenores:** confirmar no editor que os rótulos com `<` e `≤` aparecem no Mermaid (senão, usar `#lt;`); opcionalmente, passar o dicionário `inicio`, repetido em `system_k` e `detetar_inseguro`, para uma função própria.
    - **Secção 5, `chc_pre(dominio, w, b)`:**
      - aqui usa-se `transicoes`, porque uma CHC é uma implicação entre um predicado no estado `x` e outro no estado `x1`;
      - preparar `ops`, os estados `x` e `x1`, as transições e a lista de todas as variáveis para os `ForAll`;
      - um predicado desconhecido por local intermédio (`W_loop`, `W_body`, `W_soma`); `error` e `stop` são as constantes True e False, e `system` é a pergunta final;
      - uma cláusula por aresta, lida da direita para a esquerda (se o destino está no wp, a origem também está): para `error`, $T \to W_{\text{origem}}(x)$; para `stop`, nenhuma; a partir de `system`, $T \wedge W_{\text{loop}}(x_1) \to \text{False}$; nas outras, $T \wedge W_{\text{destino}}(x_1) \to W_{\text{origem}}(x)$;
      - devolver as cláusulas e o dicionário dos predicados aplicados a `x`, para os ler do modelo.
    - **Cuidados:** cada cabeça tem de ser um único predicado ou False, por isso não juntar arestas com `Or`; `sat` significa que existe uma sobre-aproximação de $\mathsf{wp}^\ast(\mathsf{E})$ disjunta dos estados iniciais, ou seja, seguro, e `unsat` significa inseguro; as cláusulas vão para o texto da secção 5. O ciclo sobre as arestas é genérico, e `chc_pos` será o mesmo ciclo com as setas no outro sentido.
    - **Como testar:** usar `detetar_inseguro` como oráculo. Para $w = 4$ e cada $B$ de 1 a 16, `chc_pre` deve dar `unsat` exatamente quando `detetar_inseguro` diz «inseguro», nos dois domínios.


## Registo 7

### Registo de apoio — revisão de `chc_pre` e guia para `chc_pos` (secção 6)

    **Prompt (Claude):**

    > (código de `chc_pre`)
    >
    > reve este codigo e indica a estrutura que devo utilizar para a secção 6

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu a estrutura da secção 6, sem código:)*

    - **Revisão:** `chc_pre` está correta. Para $w = 4$ e todos os $B$ de 1 a 16, e para $w = 6$ com $B \in \{1, 20, 48, 49, 50, 64\}$, dá `unsat` exatamente quando `detetar_inseguro` diz «inseguro», nos dois domínios, em no máximo 0,3 s e sem nenhum `unknown`. Gera 5 cláusulas e o modelo deixa ler o predicado de `loop`. Nada a corrigir.
    - **`chc_pos(dominio, w, b, com_assert=False)`:** é o mesmo ciclo sobre as arestas, com as setas no sentido contrário. Os predicados `P_loop`, `P_body` e `P_soma` representam os estados alcançáveis em cada local (invariantes).
    - **Uma cláusula por aresta, ligada ao princípio de indução:**
      - a partir de `system`: $T \to P_{\text{loop}}(x_1)$, a initiation;
      - para `error`: $P_{\text{origem}}(x) \wedge T \to \text{False}$, a safety;
      - para `stop`: nenhuma, exceto a do `assert`;
      - nas outras: $P_{\text{origem}}(x) \wedge T \to P_{\text{destino}}(x_1)$, a induction.
    - **A cláusula do `assert`:** com `com_assert=True`, $P_{\text{loop}}(x) \wedge T \wedge \neg\text{post}(x_1) \to \text{False}$. A pós-condição deve ir para uma função nova, `pos_condicao`, reutilizável em `verificar_assert`. Em BitVec os quadrados dão a volta em $w$ bits, por isso as contas fazem-se em $2w$ bits, com `z3.ZeroExt`; em Int não há volta, mas a aritmética deixa de ser linear.
    - **Leitura do resultado:** `sat` significa que os estados alcançáveis nunca tocam o erro (seguro); `unsat` significa inseguro. A leitura é a mesma de `chc_pre`, mas a explicação muda.
    - **Opcional:** passar o ciclo comum a `chc_pre` e `chc_pos` para uma função genérica da secção 3.
    - **Como testar:** `chc_pos` contra `detetar_inseguro` para $w = 4$ e todos os $B$; concordância com `chc_pre` (`test_pre_pos_concordam`); com `com_assert=True` e um $B$ seguro, espera-se `sat`, mas pode demorar ou dar `unknown`, o que vai para os limites da secção 7; testar `pos_condicao` com o $r$ do simulador (verdadeiro) e com $r + 1$ (falso).


## Registo 8

### Registo de apoio — revisão de `pos_condicao` e `chc_pos` e guia para a secção 7

    **Prompt (Claude):**

    > (código de `pos_condicao` e `chc_pos`)
    >
    > reve o codigo e guia me para fazer a secção 7

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu um guia passo a passo da secção 7, sem código:)*

    - **Revisão:** as duas funções estão corretas. `pos_condicao` é verdadeira exatamente quando $r = \lfloor\sqrt{n}\rfloor$, com $w = 4$ e $w = 8$, nos dois domínios, mesmo quando $r^2$ daria a volta em $w$ bits. `chc_pos` coincide com `detetar_inseguro` e com `chc_pre` para $w = 4$ e todos os $B$, e gera 5 cláusulas (6 com o `assert`).
    - **Primeiros resultados para a secção 7:** `chc_pos` em BitVec com $w = 6$ dá `unknown` aos 30 s para $B = 48$ e $B = 49$, que `chc_pre` resolve em menos de 1 s. Com o `assert` e $w = 4$: em BitVec dá `sat` com $B = 9$ e `unsat` com $B = 10$; em Int dá `unknown`, porque a não linearidade bloqueia o Spacer.
    - **De onde vem o B de cada $w$:** fazer já `executar_concreto` e `menor_input_com_erro` da secção 8; o maior $B$ seguro é o menor $n$ que dá erro. Acrescentar a `experiencias_spacer` um parâmetro `b_de_w`, que por omissão usa `b_maximo`.
    - **`correr_spacer`:** escolher o gerador com um dicionário (`"pre"`, `"pos"` e um terceiro, `"pos_assert"`); valor inválido dá `ValueError`; resolver com `solve_horn`; traduzir sat/unsat/unknown para seguro/inseguro/inconclusivo; devolver também o invariante de `loop` (cortado) e o `max_unfold` usado.
    - **`experiencias_spacer`:** para cada $w$, calcular B uma só vez e correr domínio → sistema → caso (B e B+1), com a coluna «caso».
    - **Cuidados:** são até 48 chamadas, até 24 minutos no pior caso; **poda**: um par (domínio, sistema) que deu `unknown` num $w$ não é corrido nos $w$ seguintes, o que deve ser justificado; barra de progresso com `mo.status.progress_bar`; começar pelos $w$ pequenos.
    - **Experiência extra:** o efeito de `max_unfold`, numa célula atrás do botão, com um caso inseguro ($w = 6$, $B + 1$) nos dois sistemas, com `max_unfold` = 10 e 0.
    - **Perguntas para o texto da secção:** até que $w$ cada par chega; BitVec contra Int; pré contra pós; seguro contra inseguro; o tipo de invariante; o efeito de `max_unfold`; o resultado do `assert`. Perto do timeout, os resultados variam entre execuções, e isso deve ser dito.


## Registo 9

### Registo de apoio — revisão da secção 7 e guia para a secção 8

    **Prompt (Claude):**

    > (código de `executar_concreto`, `menor_input_com_erro`, `correr_spacer` e `experiencias_spacer`)
    >
    > reve e indica a estrutura que devo utilizar nas proximas funções

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu a estrutura da secção 8, sem dar o invariante nem a fórmula de B:)*

    - **Revisão:** está tudo correto. `executar_concreto` coincide com um simulador de referência em todos os $n$ com $w \le 12$, e o $r$ devolvido é sempre $\lfloor\sqrt n\rfloor$; `menor_input_com_erro` é instantânea até $w = 12$; a poda de `experiencias_spacer` funciona; `mo.status.progress_bar` é a API certa nesta versão do Marimo.
    - **Dois ajustes:** `executar_concreto` deve fazer `% M` em `r + 1` e `t + 2`, para ser fiel à aritmética de $w$ bits e poder confirmar que essas somas não transbordam; quando `b_maximo` estiver feita, tirar o `b_de_w` da célula da secção 7 e testar que as duas funções coincidem.
    - **Função nova, `transicao_ciclo`:** compõe as arestas de `transicoes` com estados intermédios (regra da composição da ficha 11) e devolve o `passo` (loop → body → soma → loop), o `erro`, a `saida`, a `entrada` e os estados `x` e `x3`. Assim, as provas ficam ligadas ao mesmo modelo das CHCs.
    - **`invariante`:** encontrá-lo a partir dos valores de $(r, s, t)$ em `loop` numa execução concreta: uma relação linear entre $t$ e $r$, uma entre $s$ e $r$, e uma que ligue $r$ a $n$ e que se mantenha à saída; mais a restrição do input. Em BitVec, os produtos podem dar a volta: fazer as contas em $2w$ bits ou limitar $r$, e justificar.
    - **`provar_seguro`:** com `valido`, as condições initiation, induction, safety e «sem overflow em $r+1$ e $t+2$». A última torna o modelo Int fiel ao de $w$ bits, o que fica por justificar na secção 2.
    - **`verificar_assert`:** uma chamada a `valido`, com `pos_condicao` à saída do ciclo.
    - **`provar_inseguro`:** obter um $n$ com `detetar_inseguro`, gerar o traço concreto e validá-lo contra `transicoes`, aresta a aresta.
    - **`b_maximo`:** deduzir a fórmula a partir dos valores de `menor_input_com_erro` e do valor de $s + t$ no momento da soma; testar contra a força bruta para $w$ de 2 a 16.
    - **`provar_seguro_para_todo_w`:** em Int, com $2^w = m \cdot m$ e $m = 2^{w/2}$ simbólico, as mesmas condições escritas à mão com $m \ge 1$. Prova para todo o $m \ge 1$, o que é mais forte do que o pedido. Se o solver não responder, simplificar substituindo $s$ pela sua expressão em $r$.
    - **Insegurança para todo o $w$ (opcional):** satisfazer o invariante não basta, porque ele sobre-aproxima; é preciso mostrar que o estado de erro é mesmo alcançado.


## Registo 10

### Registo de apoio — revisão da secção 8 e guia para a secção 9 (terminação)

    **Prompt (Claude):**

    > (código de `transicao_ciclo`, `provar_seguro`, `provar_seguro_para_todo_w`, `provar_inseguro` e `verificar_assert`)
    >
    > reve então todo o codigo e guia me para a proxima secção

    **Resposta do LLM:**

    ---

    *(O LLM testou e reviu o código e deu um guia passo a passo da secção 9, sem dar a função de ranking:)*

    - **Revisão:** `invariante` e `b_maximo` não foram enviadas, e foram testadas com versões equivalentes. `provar_seguro_para_todo_w` dá as quatro condições verdadeiras; `provar_seguro` com B dá tudo verdadeiro e com B+1 só a safety falha, para $w$ até 32, nos dois domínios; `verificar_assert` dá verdadeiro; `provar_inseguro` encontra $n = B$ com B+1 e valida o traço contra `transicoes`; `transicao_ciclo` está correta.
    - **Problema 1, o invariante em BitVec:** com os quadrados calculados em $w$ bits, dão a volta, e a safety falha para $w \ge 4$. As contas em $2w$ bits funcionam, mas são lentas com $w = 32$; é preferível um **limite superior em $r$**, deduzido do próprio invariante, que impede a volta e mantém as contas em $w$ bits.
    - **Problema 2, `provar_inseguro` com $w$ grande:** com `K_MAX = 64`, falha a partir de $w = 14$. Acrescentar um parâmetro `k_max` e devolver `"inseguro": None` (inconclusivo) quando nada é detetado, em vez de `False`.
    - **Pormenor:** comentar em `provar_seguro_para_todo_w` que o invariante escrito à mão tem de coincidir com `invariante`.
    - **Ajuste para a secção 9:** `transicao_ciclo` deve devolver também as 16 variáveis dos quatro estados, para os `ForAll` de `chc_ranking`.
    - **`funcao_ranking`:** uma expressão $V$ com $V \ge 0$ e $V' < V$ em cada iteração que não termina em erro. Pensar na variável que muda sempre no mesmo sentido e na que nunca muda. Em BitVec, cuidado com a última iteração: uma subtração pode dar a volta e ficar enorme.
    - **`chc_ranking`:** sem `vc_gen`, porque a condição de ranking fala de dois estados. Três cláusulas sobre todas as variáveis do ciclo: entrada → Inv; Inv ∧ passo → Inv; Inv ∧ passo ∧ ¬($V_0 \ge 0 \wedge V_3 < V_0$) → False, com comparações sem sinal em BitVec. O invariante é encontrado pelo Spacer, e pode ser muito mais simples do que o da secção 8. Terminar em erro conta como terminação.
    - **Testes de `chc_ranking`:** `sat` com $B$ e com $2^w$, nos dois domínios; com uma função que não decresce tem de dar `unsat`.
    - **`termina_lookahead`:** reutiliza `wp_loop` com stop ≡ True e erro ≡ `erro_termina`, substitui o estado inicial e testa a validade pela negação: `input(n, b) ∧ ¬loop_k(n, 0, 1, 1)`. A função `estado_inicial` evita repetir a substituição.
    - **`lookahead_minimo`:** calcula as aproximações uma só vez e devolve o primeiro $k$ válido, ou `None`. Deve coincidir com o maior número de iterações de `executar_concreto` mais 1.
    - **Texto da secção 9:** que $V$ e porque é válida nos dois domínios; que invariante o Spacer encontrou e porque basta; como cresce o custo das duas técnicas com $w$; qual a técnica principal e porquê.


## Registo 11

### Registo de apoio — revisão da secção 9 e das correções da secção 8, e guia para `resumir_resultados` (secção 10)

    **Prompt (Claude):**

    > (código da secção 9 — `estado_inicial`, `funcao_ranking`, `chc_ranking`, `termina_lookahead`, `lookahead_minimo` e a célula de resultados com botão — e das pequenas correções das funções da secção 8)
    >
    > reve o codigo e guia me para a proxima secção

    **Resposta do LLM:**

    ---

    - **Revisão:** a secção 9 e as correções da secção 8 (`transicao_ciclo` com as variáveis, o invariante com $r$ limitado, `provar_inseguro` com `k_max`) estão de acordo com o guia anterior. A secção 10 tem só uma função, `resumir_resultados`; o resto é a célula que a mostra.
    - **Objetivo de `resumir_resultados`:** juntar numa só tabela os resultados das secções 4, 7, 8 e 9, para se ver de relance se tudo bate certo. Não corre nada de novo: só lê as listas que as outras células já produziram.
    - **Colunas, sempre pela mesma ordem:** secção, experiência, parâmetros, resultado, **confere** e tempo (s). A coluna «confere» é nova: deve ser acrescentada à docstring.
    - **Coluna «confere»:** ✓ quando o resultado é o esperado, ✗ quando é o contrário (sinal de erro no código), — quando não há resposta (limite do solver, caso não testado). O esperado vem de `b_maximo`: com $B$ é seguro, com $B+1$ é inseguro. Como `b_maximo` é da secção 8, o texto deve dizer que a tabela usa o resultado da secção 8 para avaliar as outras.
    - **Quatro blocos independentes**, cada um dentro de `if … is not None`, pela ordem 4, 7, 8, 9. Se tudo for `None`, devolve `[]`. Criar dicionários novos e nunca alterar as listas recebidas; usar `.get`, porque as linhas podadas da secção 7 não têm todas as chaves.
    - **Secção 4:** «inseguro (k = …, n = …)» ou «nada detetado até k = K_MAX»; confere se `inseguro` coincide com $B > B(W)$.
    - **Secção 7:** a experiência é o sistema; os parâmetros juntam domínio, $w$ e o caso ($B$ ou $B+1$); o resultado é a leitura. Inconclusivo e não testado dão —.
    - **Secção 8:** uma linha por $w$, com $B(w)$, a força bruta e as duas provas; ✓ só se as três condições forem verdadeiras, — se alguma for `None`.
    - **Secção 9:** a experiência é a técnica; `sat` ou «k = …» dão ✓, `unknown` ou «não determinado» dão —, `unsat` dá ✗.
    - **Opcional:** na célula, uma linha de resumo com as contagens de ✓, ✗ e —, calculada fora da função.
    - **Testes:** tudo `None` dá `[]`; uma linha inventada por secção dá 4 linhas com as mesmas chaves e as entradas ficam inalteradas; uma linha da secção 7 com caso $B$ e leitura «inseguro» dá ✗.


## Registo 12

### Registo de apoio — testes de todo o `raiz_quadrada.py` (`test_raiz_quadrada.py`)

    **Prompt (Claude):**

    > (ficheiro `raiz_quadrada.py` com todas as funções escritas)
    >
    > faz me testes que cubram todo o ficheiro raiz_quadrada.py

    **Resposta do LLM:**

    ---

    - **Ideia central:** validar o modelo simbólico contra uma referência independente, o simulador concreto `executar_concreto`, que por sua vez é validado contra `math.isqrt`. Assim, um erro numa fórmula aparece como uma diferença entre o solver e a execução real.
    - **Organização:** 46 testes `unittest` em 8 classes, uma por parte do notebook (`TestGenerico`, `TestSimulador`, `TestModelo`, `TestWp`, `TestCHC`, `TestB`, `TestTerminacao`, `TestResultados`), nenhum com `skipTest`, e uma tabela no topo a dizer o que cada teste verifica. Usam $w$ pequenos (até 16) para a bateria correr em menos de um minuto.
    - **Funções auxiliares escritas à parte do código testado:** `traco_concreto` (execução com a lista dos locais visitados), `avaliar` (valor de uma fórmula com constantes, em z3 ou pySMT), `pares_estados` e `diagrama_mermaid`.
    - **Propriedades verificadas:**
      - fidelidade do modelo: cada passo concreto satisfaz a sua aresta de `transicoes` e nenhuma outra, nas duas bibliotecas e nos dois domínios; o diagrama tem as mesmas arestas;
      - aritmética de $w$ bits: comparações sem sinal, overflow exatamente na fronteira $2^w$, `input` com $b \ge 2^w$;
      - as três técnicas de segurança (wp iterativo, CHCs `pre` e `pos`, provas com invariante) dão a mesma resposta que a força bruta para todos os $B$ com $w = 4$;
      - maior B: `b_maximo` igual à força bruta até $w = 14$; seguro com $\mathsf{B}$ até $w = 16$, traço real até ao erro com $\mathsf{B}+1$, e `k_max` com $w = 14$;
      - terminação: a função de ranking decresce nas execuções concretas, uma função errada ($V = s$) dá `unsat`, e o look-ahead mínimo é o maior número de iterações mais 1;
      - resultados: a tabela final tem formato uniforme, não altera as entradas e denuncia resultados contrários ao esperado.
    - **Poda de `experiencias_spacer`:** testada com um `correr_spacer` falso (`mock.patch`), sem chamar o Spacer.
    - **Testes de mutação:** 10 erros típicos introduzidos no módulo (comparação com sinal, overflow com `>`, `t + 1`, cláusula do erro em falta, ranking `n - s` em BitVec, invariante sem limite, `b_maximo + 1`, `pos_condicao` em $w$ bits, «confere» sempre ✓, transformador sem substituição) são todos apanhados.
    - **Correção encontrada:** `test_maior_b` mostrou que, na secção 8 de `resumir_resultados`, um $\mathsf{B}(w)$ diferente da força bruta com uma prova inconclusiva dava «—» em vez de «✗». A ordem das verificações foi corrigida no código final.


## Link da conversa: https://claude.ai/share/afecc884-5c83-416a-863f-9498b33d8baa
