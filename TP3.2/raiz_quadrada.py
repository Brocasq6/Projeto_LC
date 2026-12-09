# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo",
#     "pysmt",
#     "z3-solver",
# ]
# ///

import marimo

__generated_with = "0.25.1"
app = marimo.App(width="medium")

with app.setup:
    import time
    from pathlib import Path

    import marimo as mo
    import z3
    from pysmt.shortcuts import (
        BV,
        BVAdd,
        BVULE,
        BVULT,
        And,
        Bool,
        Equals,
        GE,
        Implies,
        Int,
        LE,
        LT,
        Not,
        Or,
        Plus,
        Solver,
        Symbol,
        simplify,
    )
    from pysmt.typing import INT, BVType

    # ------------------------------------------------------------------
    # Parâmetros (alterar aqui; o resto do notebook lê estes valores)
    # ------------------------------------------------------------------
    W = 8                                  # número de bits (par) usado nos exemplos
    W_EXPERIENCIAS = (2, 4, 6, 8, 10, 12)  # valores de w testados com o Spacer
    B = (2 ** (W // 2) - 1) ** 2           # maior B para W (fórmula de b_maximo, secção 8)
    DOMINIOS = ("bv", "int")               # BitVec(w) e Int com 0 <= x < 2^w
    SISTEMAS = ("pre", "pos", "pos_assert")  # sistemas de CHCs das secções 5 e 6
    SOLVER = "z3"                          # solver do pySMT (secções 4 e 9.2)
    SPACER_TIMEOUT_MS = 30_000             # timeout por chamada ao Spacer
    MAX_UNFOLD = 0                         # profundidade máxima do Spacer (spacer.max_level); 0 = sem limite
    K_MAX = 64                             # profundidade máxima das aproximações wp^k e dos look-aheads
    LOCAIS = ("system", "loop", "body", "soma", "stop", "error")


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Raiz quadrada inteira — verificação com CFA, wp e CHCs

    **Índice**

    1. Descrição do problema e abordagem
    2. Escolhas
    3. Código genérico (reutilizável)
    4. CFA e weakest pre-condition — alínea 1
    5. CHCs orientadas às pré-condições — alínea 2
    6. CHCs orientadas às pós-condições — alínea 2
    7. Spacer em BitVec e em Int: limites encontrados — alínea 2
    8. Maior B em função de w — alínea 3
    9. Terminação — alínea 4
    10. Resultados
    11. Conclusão
    12. Uso de ferramentas LLM
    13. Apêndice
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 1. Descrição do problema e abordagem

    Programa a verificar:

    ```python
    INPUT  n
    assume 0 <= n < B
    r, s, t = 0, 1, 1
    while s <= n:
        r, t = r + 1, t + 2
        s = s + t
    OUTPUT r
    assert r^2 <= n < (r+1)^2
    ```

    As variáveis $n, r, s, t$ são inteiros sem sinal de $w$ bits, com $w$ par. O estado de erro
    é o *overflow* na soma $s + t$.

    Pretende-se:

    1. identificar o CFA (locais, guardas, wp de cada local, locais `error` e `stop`);
    2. escrever os dois sistemas de CHCs (pré- e pós-condições) e resolvê-los com o Spacer
       em `BitVec` (w pequeno) e em `Int`, documentando os limites;
    3. determinar o maior $\mathsf{B}$ em função de $w$ para o qual `error` é inacessível e
       provar que o programa é seguro para $\mathsf{B}$ e inseguro para $\mathsf{B}+1$;
    4. provar a terminação com uma função de ranking codificada em CHCs ou com look-aheads.

    **Abordagem**

    As quatro alíneas assentam no mesmo modelo: as transições do CFA são escritas uma só vez
    (`transicoes`) e servem para o pySMT e para o z3, em `BitVec(w)` e em `Int`. Da ficha 11
    vem a construção das definições recursivas (sp em `system`, wp nos outros locais) e a sua
    iteração até ordem $k$, que deteta o erro e, com `stop ≡ True`, dá os look-aheads da
    terminação. Do CHC.ipynb vêm as CHCs e o Spacer: as mesmas definições dão o sistema
    orientado às pré-condições (incógnitas wp) e o orientado às pós-condições (invariantes por
    local), e a condição de ranking é codificada da mesma forma. O maior $\mathsf{B}(w)$ é
    deduzido do invariante do ciclo, provado indutivo para $w$ concretos e, com
    $2^w = m^2$ simbólico, para todo o $w$ par; o contra-exemplo para $\mathsf{B}+1$ é um traço
    concreto validado contra as transições. Todos os resultados simbólicos são comparados com
    um simulador concreto em $w$ bits (`executar_concreto`), e a secção 10 junta-os numa tabela
    que assinala qualquer resultado contrário ao esperado.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 2. Escolhas

    Decisões de ferramentas e de modelação.

    | Decisão | Opção tomada | Justificação |
    | --- | --- | --- |
    | Bibliotecas | pySMT nas secções 4 e 9.2 (como na ficha 11); z3 nas CHCs (como no CHC.ipynb) | O pySMT tem `substitute` e `simplify`, que tornam direta a iteração das definições recursivas, mas não dá acesso ao Spacer. O custo de usar as duas é ter duas representações das fórmulas; `ops_dominio` e `declarar_estado` escondem essa diferença, e por isso `transicoes` é escrita uma só vez. |
    | Locais do CFA | `r, t = …` (`body`) separado de `s = s + t` (`soma`) | Cada local tem um só tipo de comando (guarda ou atribuição), e cada definição recursiva usa uma só regra de wp. A guarda de overflow fica no local `soma`, onde `t` já tem o valor novo, que é o que entra na soma. |
    | Primeiro local | `system` com sp (havoc + guarda), restantes com wp | Como na ficha 11: `n` é um input arbitrário (havoc) restringido pelo `assume`. Com sp, `system` é uma fórmula com `n` livre, e a pergunta «há um input que chega ao erro?» é a satisfazibilidade dessa fórmula. |
    | Modelação de `(system, loop)` | `mantem("n")`, com a restrição do input sobre `x["n"]` | Equivale a pôr a guarda em `x1["n"]`, porque as duas cópias de `n` são iguais. Assim todas as arestas seguem o mesmo padrão (guarda sobre o estado de partida mais atualização), e `n` é mantido explicitamente como nas outras arestas. |
    | Estado de erro | só o overflow em $s + t$, com o `t` já atualizado | É o erro pedido no enunciado. $r+1$ e $t+2$ não são erro, e a secção 8 prova que nunca transbordam enquanto o ciclo corre (condição «sem overflow em r+1 e t+2»): como $t + 2 \le s + t$, transbordariam depois de $s + t$. |
    | `assert` final | pós-condição do local `stop`, verificada à parte | O estado de erro é só o overflow; o `assert` é correção parcial, uma propriedade diferente da segurança. É verificado com o sistema `pos_assert` (secção 7) e com `verificar_assert` (secção 8). |
    | Domínio `Int` | $0 \le n < 2^w$ e overflow como $s + t \ge 2^w$ | O modelo `Int` é fiel ao de $w$ bits enquanto nenhuma operação passa de $2^w$ sem ser detetada. A única que pode passar é $s + t$, que é exatamente a guarda de erro; $r + 1$ e $t + 2$ ficam abaixo de $2^w$ (prova na secção 8). |
    | Sistemas de CHCs | pré = incógnitas wp (para trás); pós = invariantes por local (para a frente) | Nos dois, `sat` quer dizer que existem predicados que satisfazem todas as cláusulas: no pré, conjuntos de estados que levam ao erro sem nenhum ser inicial; no pós, invariantes que excluem o erro. Logo `sat` = seguro e `unsat` = há um caminho concreto até `error` = inseguro. `unknown` é inconclusivo. |
    | Parâmetros do Spacer | timeout de 30 s, `MAX_UNFOLD = 0` | Com 30 s por chamada, as experiências completas demoram cerca de 6 min. Com `max_unfold = 10` (o valor do CHC.ipynb), o Spacer não chega ao contra-exemplo de $w = 6$ com $\mathsf{B}+1$, que precisa de 7 iterações de 3 arestas, e devolve inconclusivo; por isso o valor por omissão é sem limite. |
    | Prova de B | w concretos com o solver + argumento para todo o w | Um teste para $w$ concretos só cobre esses $w$. Com $2^w = m^2$ e $m = 2^{w/2}$ simbólico, a prova em `Int` vale para todo o $m \ge 1$, e portanto para todo o $w$ par. |
    | Terminação | ranking em CHCs (9.1) como principal; look-aheads (9.2) como confirmação | O ranking resolve-se em menos de 1 s para todos os $w$ testados, enquanto o menor look-ahead é $k = 2^{w/2} - 1$ e cresce exponencialmente com $w$. Terminar em `error` conta como terminar: o programa para. A condição de ranking só é exigida nas iterações que voltam a `loop`, e uma iteração que termina em erro não volta. |
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 3. Código genérico (reutilizável)

    Funções que não conhecem este programa: recebem fórmulas, transições ou listas de CHCs e
    podiam ser usadas noutro problema. Vêm do CHC.ipynb (`solve_horn`, `vc_gen`) e da ficha 11
    (iteração de um transformador de predicados).

    **Diferenças em relação às versões originais:**

    - `solve_horn`: o original do CHC.ipynb tem `max_unfold = 10` por omissão e devolve o
      modelo ou a prova. Aqui o valor por omissão é `MAX_UNFOLD = 0` (sem limite), porque com 10
      níveis o Spacer não chega aos contra-exemplos a partir de $w = 6$ (secção 7). Há um
      timeout (`SPACER_TIMEOUT_MS`), para uma experiência difícil acabar em `unknown` em vez de
      bloquear o notebook, e a função devolve também o tempo, que entra nas tabelas. Não pede a
      prova em caso de `unsat`, porque só se usa a leitura «inseguro». As simplificações
      `xform.*` ficam sempre desligadas, para o z3 não fundir os predicados dos vários locais.
    - `vc_gen`: o original recebe um objeto `Ts`; aqui recebe diretamente os sorts, as
      fórmulas e as variáveis, sem precisar dessa classe. Gera as mesmas três cláusulas.
      `chc_pos` e `chc_ranking` seguem o mesmo esquema, mas com um predicado por local e com
      estados intermédios, por isso não a chamam; fica como base desse esquema e é testada à parte.
    - `valido`: devolve três valores (`True`, `False` com contra-exemplo, ou `None` quando o
      z3 responde `unknown`), para não confundir «não sei» com «falso».
    - `iterar_transformador`: devolve a lista de todas as aproximações $P_0, \dots, P_k$ e não
      só a última. Assim `detetar_inseguro` e `lookahead_minimo` calculam-nas uma só vez e
      testam cada $k$, em vez de repetirem o desdobramento para cada $k$ (custo quadrático).
    - `chc_para_texto` e `tabela` só servem para mostrar resultados no notebook.
    """)
    return


@app.function
def solve_horn(chc, timeout_ms=SPACER_TIMEOUT_MS, max_unfold=MAX_UNFOLD):
    # Entrega as cláusulas de Horn ao Spacer e diz se o programa é seguro (sat),
    # inseguro (unsat) ou se não decidiu a tempo (unknown). Devolve também o tempo.
    """Resolve uma lista de CHCs (z3) com o motor Spacer, como no CHC.ipynb.

    Devolve (resultado, modelo, tempo):
      - resultado: z3.sat, z3.unsat ou z3.unknown;
      - modelo: o modelo de z3 se `sat`, senão None;
      - tempo: segundos gastos na chamada a `check`.
    `max_unfold = 0` significa sem limite de níveis (spacer.max_level).
    """
    solver = z3.SolverFor("HORN")
    solver.set("engine", "spacer")
    # desligamos estas simplificações para o z3 não fundir os predicados dos vários locais
    solver.set("xform.inline_eager", False)
    solver.set("xform.inline_linear", False)
    solver.set("xform.slice", False)
    if max_unfold > 0:
        solver.set("spacer.max_level", max_unfold)
    solver.set("timeout", timeout_ms)
    solver.add(chc)

    inicio = time.perf_counter()
    resultado = solver.check()
    tempo = time.perf_counter() - inicio

    modelo = solver.model() if resultado == z3.sat else None  # sat = existe invariante (seguro)
    return resultado, modelo, tempo


@app.function
def vc_gen(sig, init, trans, bad, pre_vars, post_vars):
    # Gera as 3 regras para provar um invariante: começo, passo e segurança.
    # O invariante é uma incógnita que o Spacer tem de descobrir.
    """Gera as CHCs do princípio de indução (initiation, induction, safety) com um único
    predicado Inv, como o vc_gen do CHC.ipynb.

    sig: lista de sorts das variáveis de estado; init, bad: fórmulas z3 sobre pre_vars;
    trans: fórmula z3 sobre pre_vars e post_vars.
    Devolve (lista de CHCs, Inv aplicado a pre_vars).
    """
    inv = z3.Function("Inv", *sig, z3.BoolSort())
    inv_pre = inv(*pre_vars)
    inv_pos = inv(*post_vars)
    variaveis = list(pre_vars) + list(post_vars)

    initiation = z3.ForAll(variaveis, z3.Implies(init, inv_pre))
    induction = z3.ForAll(variaveis, z3.Implies(z3.And(inv_pre, trans), inv_pos))
    safety = z3.ForAll(variaveis, z3.Implies(z3.And(inv_pre, bad), z3.BoolVal(False)))
    return [initiation, induction, safety], inv_pre


@app.function
def valido(formula, timeout_ms=60_000):
    # Vê se uma fórmula é sempre verdadeira: procura um caso em que seja falsa.
    # Se não houver nenhum, é válida; se houver, devolve esse contra-exemplo.
    """Verifica com z3 se `formula` é válida (testa a satisfazibilidade da negação).

    Devolve (True, None) se válida, (False, contra-exemplo) se não, (None, None) se unknown.
    """
    solver = z3.Solver()
    solver.set("timeout", timeout_ms)
    solver.add(z3.Not(formula))  # procura um contra-exemplo
    resultado = solver.check()
    if resultado == z3.unsat:  # a negação não tem solução: a fórmula é válida
        return True, None
    if resultado == z3.sat:  # o modelo é um contra-exemplo
        return False, solver.model()
    return None, None


@app.function
def iterar_transformador(transformador, inicial, k):
    # Desdobra o ciclo k vezes (como na ficha 11) e guarda o resultado de cada passo.
    """Aplica k vezes um transformador de predicados (fórmula pySMT -> fórmula pySMT) a partir
    de `inicial`, simplificando em cada passo, como no Exercício 3 da ficha 11.

    Devolve a lista [P_0, P_1, ..., P_k] das aproximações.
    """
    aproximacoes = [inicial]  # P_0
    for _ in range(k):  # sempre k passos: a lista fica com k + 1 elementos
        aproximacoes.append(simplify(transformador(aproximacoes[-1])))
    return aproximacoes


@app.function
def chc_para_texto(chc):
    # Só para mostrar: escreve as cláusulas de Horn como texto legível.
    """Texto legível de uma lista de CHCs (cláusulas separadas por uma linha em branco),
    para mostrar com mo.md."""
    # linha em branco entre cláusulas: o z3 escreve muitas vezes uma cláusula em várias linhas
    return "\n\n".join(str(clausula) for clausula in chc)


@app.function
def tabela(linhas, colunas=None):
    # Só para mostrar: põe uma lista de resultados numa tabela do Marimo.
    """Mostra uma lista de dicionários como tabela do Marimo (mo.ui.table), sem paginação."""
    if not linhas:
        return mo.md("_Sem resultados._")

    def _valor(v):  # z3.sat, modelos, fórmulas e tuplos passam a texto legível
        return v if isinstance(v, (int, float, bool, str, type(None))) else str(v)

    if colunas is not None:
        linhas = [{c: linha.get(c) for c in colunas} for linha in linhas]
    linhas = [{c: _valor(v) for c, v in linha.items()} for linha in linhas]
    return mo.ui.table(linhas, pagination=False, selection=None)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 4. CFA e weakest pre-condition — alínea 1

    **O que se pretende:** identificar os locais (`system`, `loop`, `body`, `soma`, `stop`,
    `error`), as guardas e as transições, e escrever o predicado associado a cada local: sp em
    `system`, wp nos restantes, com `error` e `stop` como constantes.

    | local | comando |
    | --- | --- |
    | `system` | `INPUT n; assume 0 <= n < B; r, s, t = 0, 1, 1` |
    | `loop` | `while s <= n`: com $s \le n$ segue para `body`, com $n < s$ para `stop` |
    | `body` | `r, t = r + 1, t + 2` |
    | `soma` | `s = s + t`: com overflow segue para `error`, sem overflow volta a `loop` |
    | `stop` | `OUTPUT r` (fim normal; o `assert` é verificado à parte) |
    | `error` | overflow em $s + t$ |

    Definições recursivas, com $\mathsf{ov}(s,t)$ o overflow de $s + t$ ($s +_w t <_u s$ em
    `BitVec`, $s + t \ge 2^w$ em `Int`):

    $$
    \begin{array}{rcl}
    \mathsf{system} & \equiv & 0 \le n < \mathsf{B} \;\wedge\; \mathsf{loop}(n,0,1,1)\\
    \mathsf{loop}(n,r,s,t) & \equiv & (s \le n \to \mathsf{body}(n,r,s,t)) \;\wedge\; (n < s \to \mathsf{stop})\\
    \mathsf{body}(n,r,s,t) & \equiv & \mathsf{soma}(n,\,r+1,\,s,\,t+2)\\
    \mathsf{soma}(n,r,s,t) & \equiv & (\mathsf{ov}(s,t) \to \mathsf{error}) \;\wedge\; (\neg\mathsf{ov}(s,t) \to \mathsf{loop}(n,\,r,\,s+t,\,t))
    \end{array}
    $$

    **Regras usadas:**

    - `system` usa sp: o input `n` é um havoc seguido de `assume`, e a sp de
      `havoc n; assume φ` deixa `n` livre e conjuga $\varphi$. As atribuições
      $r, s, t \leftarrow 0, 1, 1$ entram como substituição em `loop`.
    - `body` usa a regra da atribuição, $\mathsf{wp}(x \leftarrow e, Q) = Q[e/x]$, com as
      duas substituições feitas em simultâneo.
    - `loop` e `soma` usam a regra da escolha guardada,
      $\mathsf{wp}(\text{assume } g; P \;\square\; \text{assume } \neg g; Q) = (g \to \mathsf{wp}(P)) \wedge (\neg g \to \mathsf{wp}(Q))$;
      em `soma`, o ramo sem overflow tem ainda a atribuição $s \leftarrow s + t$.

    **Valores de `error` e `stop`:**

    - Segurança: `error ≡ True` e `stop ≡ False`. Então `loop` descreve os estados a partir dos
      quais se chega ao erro, e o programa é inseguro se e só se `system` for satisfazível; o
      valor de `n` no modelo é um input que provoca o overflow.
    - Terminação (secção 9.2): `stop ≡ True` e `error ≡ False`. Então `loop` descreve os
      estados que chegam a `stop`, e o programa termina se `system` for válido para todos os
      inputs admissíveis.

    **Aproximações:** a $k$-ésima aproximação parte de $\mathsf{loop}_0 = \mathsf{False}$ e
    desdobra $k$ vezes as definições, ou seja, só vê execuções com no máximo $k$ iterações.
    Não detetar erro até $k$ diz apenas que nenhuma execução chega ao erro nessas iterações;
    pode haver uma mais longa que chega. Passa a ser exato quando $k$ é pelo menos o número
    máximo de iterações de qualquer execução, o que a secção 9.2 mede: com
    $\mathsf{B}(w)$, todas as execuções terminam em no máximo $2^{w/2} - 1$ desdobramentos
    ($k = 15$ para $w = 8$). Por isso, com `K_MAX = 64`, «nada detetado» para $w = 8$ e
    $\mathsf{B} = 225$ é uma prova de segurança, e não só uma aproximação.

    **Resultado ($w = 8$):** com $\mathsf{B} = 225$ não há erro até $k = 64$; com
    $\mathsf{B} + 1 = 226$ o erro aparece com $k = 15$ e $n = 225$, o primeiro input que deixa
    de ser admissível quando o limite é $\mathsf{B}$.
    """)
    return


@app.function
def ops_dominio(biblioteca, dominio, w):
    # Dá as operações (somar, comparar, overflow...) para inteiros de w bits (BitVec)
    # ou inteiros normais (Int), em pySMT ou em z3. Assim o resto do código serve aos dois.
    """Operações sobre inteiros sem sinal de w bits, para `biblioteca` em {"pysmt", "z3"} e
    `dominio` em {"bv", "int"}.

    Devolve um dicionário com: "tipo" (sort), "const" (int -> constante), "le", "lt"
    (comparações sem sinal), "soma", "overflow" (a + b não cabe em w bits) e
    "input" (n, b -> restrição 0 <= n < b com n de w bits).
    Também "igual", "e", "nao" e "verdade", para transicoes não depender da biblioteca.
    """
    M = 2 ** w
    if biblioteca == "pysmt" and dominio == "bv":
        ops = {
            "tipo": BVType(w),
            "const": lambda c: BV(c, w),
            "le": BVULE,
            "lt": BVULT,
            "soma": BVAdd,  # modular
            "overflow": lambda a, b: BVULT(BVAdd(a, b), a),  # a soma "deu a volta"
            # se b >= 2^w, qualquer n de w bits serve (e BV(b, w) daria erro)
            "input": lambda n, b: Bool(True) if b >= M else BVULT(n, BV(b, w)),
        }
    elif biblioteca == "pysmt" and dominio == "int":
        ops = {
            "tipo": INT,
            "const": Int,
            "le": LE,
            "lt": LT,
            "soma": Plus,
            "overflow": lambda a, b: GE(Plus(a, b), Int(M)),
            "input": lambda n, b: And(LE(Int(0), n), LT(n, Int(min(b, M)))),
        }
    elif biblioteca == "z3" and dominio == "bv":
        ops = {
            "tipo": z3.BitVecSort(w),
            "const": lambda c: z3.BitVecVal(c, w),
            "le": z3.ULE,  # sem sinal: <= e < do z3 em BitVec são com sinal
            "lt": z3.ULT,
            "soma": lambda a, b: a + b,  # modular
            "overflow": lambda a, b: z3.ULT(a + b, a),
            "input": lambda n, b: z3.BoolVal(True) if b >= M else z3.ULT(n, z3.BitVecVal(b, w)),
        }
    elif biblioteca == "z3" and dominio == "int":
        ops = {
            "tipo": z3.IntSort(),
            "const": z3.IntVal,
            "le": lambda a, b: a <= b,
            "lt": lambda a, b: a < b,
            "soma": lambda a, b: a + b,
            "overflow": lambda a, b: a + b >= M,
            "input": lambda n, b: z3.And(0 <= n, n < min(b, M)),
        }
    else:
        raise ValueError(f"combinação inválida: {biblioteca!r}, {dominio!r}")

    # operações lógicas, para o código das transições servir às duas bibliotecas
    if biblioteca == "pysmt":
        ops.update({"igual": Equals, "e": And, "nao": Not, "verdade": Bool(True)})
    else:
        ops.update({"igual": lambda a, b: a == b, "e": z3.And, "nao": z3.Not,
                    "verdade": z3.BoolVal(True)})
    return ops



@app.function
def declarar_estado(biblioteca, dominio, w, sufixo=""):
    # Cria as variáveis do programa: n, r, s e t.
    """Variáveis de estado {"n", "r", "s", "t"} na biblioteca e domínio indicados.
    O sufixo distingue as cópias (por exemplo "'" para o estado seguinte)."""
    tipo = ops_dominio(biblioteca, dominio, w)["tipo"]
    estado = {}
    for nome in "nrst":  # ordem fixa: os predicados recebem P(*estado.values())
        if biblioteca == "pysmt":
            # o pySMT não aceita o mesmo nome com tipos diferentes: o nome inclui domínio e w
            estado[nome] = Symbol(f"{nome}_{dominio}{w}{sufixo}", tipo)
        else:
            # no z3, o mesmo nome com sorts diferentes dá símbolos distintos: nomes simples
            estado[nome] = z3.Const(f"{nome}{sufixo}", tipo)
    return estado



@app.function
def transicoes(ops, x, x1, b):
    # O programa em fórmulas: uma fórmula por seta do autómato (CFA),
    # a dizer quando se passa de um estado ao outro e como mudam as variáveis.
    """Fórmulas das transições do CFA entre os estados x e x1 (dicionários de declarar_estado).

    Devolve um dicionário indexado por (origem, destino), por exemplo ("loop", "body"),
    com uma entrada por aresta do CFA.
    """
    igual, e, nao, c = ops["igual"], ops["e"], ops["nao"], ops["const"]

    def mantem(*nomes):  # as variáveis indicadas não mudam
        return e(*[igual(x1[v], x[v]) for v in nomes])

    return {
        # assume 0 <= n < B; r, s, t = 0, 1, 1
        ("system", "loop"): e(ops["input"](x["n"], b), mantem("n"),
                              igual(x1["r"], c(0)), igual(x1["s"], c(1)), igual(x1["t"], c(1))),
        # while s <= n: entra no corpo
        ("loop", "body"): e(ops["le"](x["s"], x["n"]), mantem("n", "r", "s", "t")),
        # s > n: sai do ciclo
        ("loop", "stop"): e(ops["lt"](x["n"], x["s"]), mantem("n", "r", "s", "t")),
        # r, t = r + 1, t + 2
        ("body", "soma"): e(igual(x1["r"], ops["soma"](x["r"], c(1))),
                            igual(x1["t"], ops["soma"](x["t"], c(2))), mantem("n", "s")),
        # s = s + t, sem overflow (com o t já atualizado)
        ("soma", "loop"): e(nao(ops["overflow"](x["s"], x["t"])),
                            igual(x1["s"], ops["soma"](x["s"], x["t"])), mantem("n", "r", "t")),
        # overflow em s + t: estado de erro
        ("soma", "error"): e(ops["overflow"](x["s"], x["t"]), mantem("n", "r", "s", "t")),
    }


@app.function
def desenhar_cfa():
    # Desenha o autómato do programa (6 estados e as setas entre eles).
    """Diagrama do CFA (mo.mermaid), com as guardas e atribuições em cada aresta."""
    arestas = [  # (origem, destino, rótulo): as mesmas chaves de transicoes
        ("system", "loop", "assume 0 ≤ n < B ; r, s, t ← 0, 1, 1"),
        ("loop", "body", "s ≤ n"),
        ("loop", "stop", "n < s"),
        ("body", "soma", "r, t ← r + 1, t + 2"),
        ("soma", "loop", "¬ overflow(s + t) ; s ← s + t"),
        ("soma", "error", "overflow(s + t)"),
    ]
    linhas = ["graph LR"]
    for local in LOCAIS:
        forma = f"(({local}))" if local in ("stop", "error") else f"[{local}]"
        linhas.append(f"    {local}{forma}")
    for origem, destino, rotulo in arestas:
        linhas.append(f'    {origem} -->|"{rotulo}"| {destino}')  # aspas: o rótulo tem ; e (
    linhas.append("    style error stroke:red,stroke-width:2px")
    return mo.mermaid("\n".join(linhas))


@app.function
def transformador_loop(erro, stop, w, dominio="bv"):
    # Um desdobramento do ciclo: a partir do que se sabe sobre o próximo `loop`,
    # calcula a condição no `loop` atual (regras de wp da secção 4).
    """Devolve a função L -> L' que faz um desdobramento das definições recursivas da
    secção 4 (em pySMT): L é o predicado atual de `loop`; erro e stop são Bool(True/False)."""
    ops = ops_dominio("pysmt", dominio, w)
    x = declarar_estado("pysmt", dominio, w)
    n, r, s, t = x["n"], x["r"], x["s"], x["t"]
    um, dois = ops["const"](1), ops["const"](2)

    def passo(L):
        overflow = ops["overflow"](s, t)
        # soma: s = s + t, ou erro se transbordar
        soma = And(Implies(overflow, erro),
                   Implies(Not(overflow), L.substitute({s: ops["soma"](s, t)})))
        # body: r, t = r + 1, t + 2 (substituições simultâneas)
        body = soma.substitute({r: ops["soma"](r, um), t: ops["soma"](t, dois)})
        # loop: entra no corpo se s <= n, senão vai para stop
        return And(Implies(ops["le"](s, n), body), Implies(ops["lt"](n, s), stop))

    return passo



@app.function
def wp_loop(k, erro, stop, w, dominio="bv"):
    # Desdobra o ciclo k vezes e devolve a condição no `loop` (aproximação de ordem k).
    """Aproximação de ordem k (k desdobramentos) do predicado do local `loop`, em pySMT,
    a partir das definições recursivas da secção 4, com `erro` e `stop` constantes (Bool)."""
    # loop_0 = False: ainda não conhece nenhum estado
    return iterar_transformador(transformador_loop(erro, stop, w, dominio), Bool(False), k)[-1]



@app.function
def estado_inicial(ops, x):
    # Os valores iniciais r = 0, s = 1, t = 1, prontos a substituir numa fórmula.
    """Substituição r, s, t <- 0, 1, 1 (os valores atribuídos em system), num só dicionário."""
    return {x["r"]: ops["const"](0), x["s"]: ops["const"](1), x["t"]: ops["const"](1)}


@app.function
def system_k(k, b, erro, stop, w, dominio="bv"):
    # Condição no início do programa com k desdobramentos: input válido e
    # a aproximação de ordem k do `loop` com os valores iniciais.
    """Predicado de `system` com a aproximação de ordem k de `loop`: input admissível
    (0 <= n < b) e loop_k(n, 0, 1, 1). Fórmula pySMT com n livre."""
    ops = ops_dominio("pysmt", dominio, w)
    x = declarar_estado("pysmt", dominio, w)
    inicio = estado_inicial(ops, x)
    return And(ops["input"](x["n"], b), wp_loop(k, erro, stop, w, dominio).substitute(inicio))



@app.function
def detetar_inseguro(w, b, k_max=K_MAX, dominio="bv"):
    # Procura o erro como na ficha 11: desdobra o ciclo até k_max vezes e para
    # no primeiro k em que algum input chega ao overflow (devolve esse n).
    """Segurança à maneira do Exercício 3 da ficha 11: com error ≡ True e stop ≡ False,
    procura o menor k <= k_max em que system_k é satisfazível.

    Devolve {"inseguro": bool, "k": int | None, "n": int | None}.
    """
    ops = ops_dominio("pysmt", dominio, w)
    x = declarar_estado("pysmt", dominio, w)
    inicio = estado_inicial(ops, x)
    # todas as aproximações de uma vez (chamar system_k para cada k teria custo quadrático)
    aproximacoes = iterar_transformador(
        transformador_loop(Bool(True), Bool(False), w, dominio), Bool(False), k_max)
    for k in range(1, k_max + 1):
        formula = And(ops["input"](x["n"], b), aproximacoes[k].substitute(inicio))
        with Solver(name=SOLVER) as solver:
            solver.add_assertion(formula)
            if solver.solve():  # com erro ≡ True as aproximações só crescem: este k é o mínimo
                n = solver.get_value(x["n"]).constant_value()
                return {"inseguro": True, "k": k, "n": n}
    return {"inseguro": False, "k": None, "n": None}



@app.cell
def _():
    try:
        _vista_cfa = desenhar_cfa()
    except NotImplementedError:
        _vista_cfa = mo.md("_CFA por desenhar (`desenhar_cfa`)._")
    _vista_cfa
    return


@app.cell
def _():
    try:
        deteccao_wp = [
            {"B": _b, **detetar_inseguro(W, _b)} for _b in (B, B + 1)
        ]
        _vista_wp = tabela(deteccao_wp)
    except NotImplementedError:
        deteccao_wp = None
        _vista_wp = mo.md("_Deteção iterativa por implementar (`detetar_inseguro`)._")
    _vista_wp
    return (deteccao_wp,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 5. CHCs orientadas às pré-condições — alínea 2

    **O que se pretende:** um sistema de CHCs cujas incógnitas são os predicados wp dos locais
    `loop`, `body` e `soma` (estados a partir dos quais se chega a `error`), obtido das
    definições recursivas da secção 4, com uma cláusula final que exige que `system` seja
    insatisfazível.

    Cláusulas, com $\mathsf{ov}(s,t)$ o overflow de $s + t$:

    $$
    \begin{array}{l}
    0 \le n < \mathsf{B} \;\wedge\; W_{\mathsf{loop}}(n,0,1,1) \;\to\; \mathsf{False}\\
    s \le n \;\wedge\; W_{\mathsf{body}}(n,r,s,t) \;\to\; W_{\mathsf{loop}}(n,r,s,t)\\
    W_{\mathsf{soma}}(n,r+1,s,t+2) \;\to\; W_{\mathsf{body}}(n,r,s,t)\\
    \neg\mathsf{ov}(s,t) \;\wedge\; W_{\mathsf{loop}}(n,r,s+t,t) \;\to\; W_{\mathsf{soma}}(n,r,s,t)\\
    \mathsf{ov}(s,t) \;\to\; W_{\mathsf{soma}}(n,r,s,t)
    \end{array}
    $$

    **Justificação:**

    - Cada cláusula vem de um ramo de uma definição recursiva da secção 4, com
      `error ≡ True` e `stop ≡ False`. Um ramo $g \to X(\ldots)$ da definição de um local $L$
      dá a cláusula $g \wedge X(\ldots) \to L$: se a guarda vale e o destino leva ao erro,
      então a origem também leva. O ramo de `soma` para `error` dá $\mathsf{ov}(s,t) \to W_{\mathsf{soma}}$,
      porque `error ≡ True`. Como o programa é determinista, «leva ao erro» quer dizer «a
      execução a partir deste estado chega ao erro».
    - Não há cláusula para `stop`: com `stop ≡ False`, seria $n < s \wedge \mathsf{False} \to W_{\mathsf{loop}}$,
      que é sempre verdadeira e não acrescenta nada.
    - A última cláusula (a primeira da lista) exige que `system` seja insatisfazível: nenhum
      input admissível pode começar num estado que leva ao erro.
    - **`sat`:** existem predicados que satisfazem as cláusulas. Contêm pelo menos todos os
      estados que levam ao erro e não contêm nenhum estado inicial, por isso nenhum input
      chega ao erro: o programa é **seguro**. **`unsat`:** mesmo o menor conjunto de estados
      que levam ao erro contém um estado inicial, logo há um input que chega ao erro: o
      programa é **inseguro**. `unknown` (timeout) é inconclusivo.
    """)
    return


@app.function
def chc_pre(dominio, w, b):
    # Sistema de CHCs para trás (pré-condições): uma incógnita por estado com os
    # estados que levam ao erro; nenhum estado inicial pode estar lá.
    """CHCs orientadas às pré-condições (z3), para o domínio, w e B indicados.

    Devolve (lista de CHCs, dicionário local -> predicado aplicado às variáveis de estado).
    """
    ops = ops_dominio("z3", dominio, w)
    x = declarar_estado("z3", dominio, w)
    x1 = declarar_estado("z3", dominio, w, "'")
    T = transicoes(ops, x, x1, b)
    variaveis = list(x.values()) + list(x1.values())
    tipo = ops["tipo"]

    # um predicado desconhecido por local intermédio; system, stop e error não têm
    W = {local: z3.Function(f"W_{local}", tipo, tipo, tipo, tipo, z3.BoolSort())
         for local in ("loop", "body", "soma")}

    clausulas = []
    for (origem, destino), trans in T.items():
        if destino == "stop":  # stop ≡ False: a cláusula seria trivial
            continue
        if destino == "error":  # error ≡ True: daqui chega-se ao erro
            corpo, cabeca = trans, W[origem](*x.values())
        elif origem == "system":  # system tem de ser insatisfazível
            corpo, cabeca = z3.And(trans, W[destino](*x1.values())), z3.BoolVal(False)
        else:  # se o destino está no wp, a origem também está
            corpo, cabeca = z3.And(trans, W[destino](*x1.values())), W[origem](*x.values())
        clausulas.append(z3.ForAll(variaveis, z3.Implies(corpo, cabeca)))

    return clausulas, {local: P(*x.values()) for local, P in W.items()}



@app.cell
def _():
    try:
        _vista_pre = mo.md("```\n" + chc_para_texto(chc_pre("int", 4, 2 ** 4)[0]) + "\n```")
    except NotImplementedError:
        _vista_pre = mo.md("_Sistema por gerar (`chc_pre`)._")
    _vista_pre
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 6. CHCs orientadas às pós-condições — alínea 2

    **O que se pretende:** um sistema de CHCs cujas incógnitas são os invariantes dos locais
    `loop`, `body` e `soma` (sobre-aproximações dos estados alcançáveis), no estilo do
    `vc_gen` do CHC.ipynb mas com um predicado por local.

    Cláusulas:

    $$
    \begin{array}{l}
    0 \le n < \mathsf{B} \;\to\; P_{\mathsf{loop}}(n,0,1,1)\\
    P_{\mathsf{loop}}(n,r,s,t) \;\wedge\; s \le n \;\to\; P_{\mathsf{body}}(n,r,s,t)\\
    P_{\mathsf{body}}(n,r,s,t) \;\to\; P_{\mathsf{soma}}(n,r+1,s,t+2)\\
    P_{\mathsf{soma}}(n,r,s,t) \;\wedge\; \neg\mathsf{ov}(s,t) \;\to\; P_{\mathsf{loop}}(n,r,s+t,t)\\
    P_{\mathsf{soma}}(n,r,s,t) \;\wedge\; \mathsf{ov}(s,t) \;\to\; \mathsf{False}
    \end{array}
    $$

    Com o `assert` (sistema `pos_assert`), junta-se:
    $P_{\mathsf{loop}}(n,r,s,t) \wedge n < s \wedge \neg(r^2 \le n < (r+1)^2) \to \mathsf{False}$.

    **Justificação:**

    - É o princípio de indução do `vc_gen`, com um invariante por local em vez de um só.
      A primeira cláusula é a **initiation** (os estados iniciais estão no invariante de
      `loop`); as três seguintes são a **induction**, uma por aresta interna (se a origem é
      alcançável, o destino também é); a última é a **safety** (nenhum estado alcançável em
      `soma` faz overflow).
    - `sat` quer dizer que existem invariantes indutivos que excluem o erro: o programa é
      **seguro**. `unsat` quer dizer que nenhum conjunto fechado pelas transições exclui o
      erro, nem sequer o dos estados alcançáveis: há uma execução até ao erro, e o programa é
      **inseguro**.
    - O `assert` pode entrar como mais uma cláusula de safety, porque também diz que um
      conjunto de estados (à saída do ciclo, com a pós-condição falsa) nunca é alcançável. Mas
      exige mais do solver: o invariante de `loop` tem de ser forte o suficiente para implicar
      $r^2 \le n < (r+1)^2$, o que obriga a relações não lineares ($s = (r+1)^2$) que o Spacer
      tem de descobrir sozinho. Em `BitVec`, a pós-condição é calculada em $2w$ bits para os
      quadrados não darem a volta. Por isso este sistema deixa de responder mais cedo (secção 7).
    """)
    return


@app.function
def pos_condicao(dominio, w, x):
    # A condição do assert final: r^2 <= n < (r+1)^2 (r é a raiz de n).
    """Pós-condição do programa, r^2 <= n < (r+1)^2, sobre o estado x (z3).
    Em BitVec as contas são feitas em 2w bits, para os quadrados não darem a volta."""
    n, r = x["n"], x["r"]
    if dominio == "bv":
        n2, r2 = z3.ZeroExt(w, n), z3.ZeroExt(w, r)  # w zeros à esquerda: 2w bits
        r2_mais_1 = r2 + 1
        return z3.And(z3.ULE(r2 * r2, n2), z3.ULT(n2, r2_mais_1 * r2_mais_1))
    # Int: sem volta, mas não linear (multiplicação de variáveis)
    return z3.And(r * r <= n, n < (r + 1) * (r + 1))


@app.function
def chc_pos(dominio, w, b, com_assert=False):
    # Sistema de CHCs para a frente (pós-condições): um invariante por estado,
    # como no vc_gen; opcionalmente também exige o assert final.
    """CHCs orientadas às pós-condições (z3). Com `com_assert`, acrescenta a cláusula que
    exige a pós-condição r^2 <= n < (r+1)^2 à saída do ciclo.

    Devolve (lista de CHCs, dicionário local -> predicado aplicado às variáveis de estado).
    """
    ops = ops_dominio("z3", dominio, w)
    x = declarar_estado("z3", dominio, w)
    x1 = declarar_estado("z3", dominio, w, "'")
    T = transicoes(ops, x, x1, b)
    variaveis = list(x.values()) + list(x1.values())
    tipo = ops["tipo"]

    # um invariante desconhecido por local intermédio (estados alcançáveis nesse local)
    P = {local: z3.Function(f"P_{local}", tipo, tipo, tipo, tipo, z3.BoolSort())
         for local in ("loop", "body", "soma")}

    clausulas = []
    for (origem, destino), trans in T.items():
        if destino == "stop":
            if com_assert:  # à saída do ciclo tem de valer a pós-condição
                corpo = z3.And(P[origem](*x.values()), trans,
                               z3.Not(pos_condicao(dominio, w, x1)))
                clausulas.append(z3.ForAll(variaveis, z3.Implies(corpo, z3.BoolVal(False))))
            continue
        if origem == "system":  # initiation: I ≡ True, system não tem predicado
            corpo, cabeca = trans, P[destino](*x1.values())
        elif destino == "error":  # safety: nenhum estado alcançável chega ao erro
            corpo, cabeca = z3.And(P[origem](*x.values()), trans), z3.BoolVal(False)
        else:  # induction: se a origem é alcançável, o destino também é
            corpo, cabeca = z3.And(P[origem](*x.values()), trans), P[destino](*x1.values())
        clausulas.append(z3.ForAll(variaveis, z3.Implies(corpo, cabeca)))

    return clausulas, {local: Q(*x.values()) for local, Q in P.items()}



@app.cell
def _():
    try:
        _vista_pos = mo.md("```\n" + chc_para_texto(chc_pos("int", 4, 2 ** 4)[0]) + "\n```")
    except NotImplementedError:
        _vista_pos = mo.md("_Sistema por gerar (`chc_pos`)._")
    _vista_pos
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 7. Spacer em BitVec e em Int: limites encontrados — alínea 2

    **O que se pretende:** correr os dois sistemas em `BitVec(w)` e em `Int`, para cada
    $w$ de `W_EXPERIENCIAS`, com $\mathsf{B}$ e com $\mathsf{B}+1$, e registar o resultado e o
    tempo de cada chamada.

    As experiências podem demorar vários minutos, por isso só correm com o botão.

    **Resultados (timeout de 30 s, com $\mathsf{B}(w)$ e $\mathsf{B}(w)+1$):**

    | sistema | `BitVec` | `Int` |
    | --- | --- | --- |
    | `pre` | responde até $w = 10$ (cerca de 24 s); `unknown` em $w = 12$ | responde até $w = 8$; em $w = 10$ só com $\mathsf{B}+1$ |
    | `pos` | $w = 4$; em $w = 6$ só com $\mathsf{B}+1$ | responde até $w = 8$; `unknown` em $w = 10$ |
    | `pos_assert` | $w = 4$; `unknown` em $w = 6$ | $w = 4$; em $w = 6$ só com $\mathsf{B}+1$ |

    Sempre que responde, a resposta é a esperada: seguro com $\mathsf{B}$ e inseguro com
    $\mathsf{B}+1$ (nenhum ✗ na secção 10). Os casos marcados «não testado» foram saltados
    pela poda: depois de um `unknown`, um $w$ maior só torna o problema mais difícil.

    **Justificação:**

    - **Inseguro é mais fácil do que seguro.** Com $\mathsf{B}+1$ basta encontrar uma
      execução até ao erro, uma procura de profundidade limitada. Com $\mathsf{B}$ é preciso
      encontrar um invariante, e o invariante exato tem $s = (r+1)^2$, uma relação não linear.
    - **Que invariantes encontra.** Em `Int`, o Spacer só gera desigualdades lineares sobre
      $n, r, s, t$ (por exemplo $n + t \ge 254 \to n - s < 0$): aproxima a parábola com um
      pedaço por iteração do ciclo, e o número de iterações é $2^{w/2} - 1$. Em `BitVec`, os
      invariantes são feitos de bits (`Extract`) e comparações sem sinal, o que equivale
      praticamente a enumerar os valores alcançáveis, que também crescem com $2^w$. Em
      ambos os casos o invariante cresce exponencialmente com $w$, e o timeout chega cedo.
    - **`BitVec` e `Int` comportam-se de forma diferente** porque o z3 resolve-os de forma
      diferente: `BitVec` por *bit-blasting* (cada variável vira $w$ variáveis booleanas),
      `Int` por aritmética linear. O sistema `pre` funciona melhor em `BitVec` (até $w = 10$);
      o `pos` funciona melhor em `Int` (até $w = 8$, contra $w = 4$).
    - **`MAX_UNFOLD`:** com $w = 6$ e $\mathsf{B}+1$, `max_unfold = 10` dá inconclusivo nos
      dois sistemas em cerca de 0,1 s, e sem limite dá inseguro em 0,2 a 0,3 s. O erro só
      aparece ao fim de 7 iterações de 3 arestas cada, mais fundo do que 10 níveis. Por isso o
      valor usado é 0 (sem limite).
    """)
    return


@app.function
def correr_spacer(sistema, dominio, w, b, timeout_ms=SPACER_TIMEOUT_MS, max_unfold=MAX_UNFOLD):
    # Gera um dos sistemas (pre, pos ou pos_assert), corre o Spacer e devolve
    # uma linha com o resultado, a leitura (seguro/inseguro) e o tempo.
    """Gera o sistema indicado ("pre", "pos" ou "pos_assert") e resolve-o com solve_horn.

    Devolve um dicionário com sistema, domínio, w, B, resultado (sat/unsat/unknown),
    leitura (seguro/inseguro/inconclusivo), tempo, invariante (só com sat) e max_unfold.
    """
    geradores = {
        "pre": lambda: chc_pre(dominio, w, b),
        "pos": lambda: chc_pos(dominio, w, b),
        "pos_assert": lambda: chc_pos(dominio, w, b, com_assert=True),
    }
    if sistema not in geradores:
        raise ValueError(f"sistema inválido: {sistema!r}; valores aceites: {tuple(geradores)}")

    clausulas, predicados = geradores[sistema]()
    resultado, modelo, tempo = solve_horn(clausulas, timeout_ms, max_unfold)

    if resultado == z3.sat:  # nos três sistemas, sat = existem predicados = seguro
        leitura = "seguro"
    elif resultado == z3.unsat:
        leitura = "inseguro"
    else:
        leitura = "inconclusivo"
    invariante = None
    if modelo is not None:  # o predicado de loop encontrado, cortado para caber na tabela
        invariante = str(modelo.eval(predicados["loop"])).replace("\n", " ")[:120]

    return {
        "sistema": sistema, "domínio": dominio, "w": w, "B": b,
        "resultado": str(resultado), "leitura": leitura, "tempo (s)": round(tempo, 2),
        "invariante": invariante, "max_unfold": max_unfold,
    }



@app.function
def experiencias_spacer(lista_w=W_EXPERIENCIAS, dominios=DOMINIOS, sistemas=SISTEMAS,
                        b_de_w=None):
    # Corre o Spacer para todos os w, domínios e sistemas, com B e com B+1.
    # Se um caso dá unknown, não o tenta para w maiores (poupa tempo).
    """Corre correr_spacer para todas as combinações de w, domínio e sistema, com B(w) e B(w)+1.
    Devolve a lista de linhas (dicionários) para a tabela.

    b_de_w: função w -> B(w); por omissão usa b_maximo (secção 8).
    Poda: um par (domínio, sistema) que deu unknown num w não volta a ser corrido nos w
    seguintes, porque o problema só fica mais difícil com w.
    """
    b_de_w = b_maximo if b_de_w is None else b_de_w
    linhas = []
    desistiu = {}  # (domínio, sistema) -> w em que deu unknown
    total = len(lista_w) * len(dominios) * len(sistemas) * 2
    with mo.status.progress_bar(total=total, title="Spacer") as barra:
        for w in sorted(lista_w):  # w pequenos primeiro: os resultados mais úteis chegam cedo
            B = b_de_w(w)  # uma só vez por w
            for dominio in dominios:
                for sistema in sistemas:
                    for caso, b in (("B", B), ("B+1", B + 1)):
                        par = (dominio, sistema)
                        if par in desistiu and desistiu[par] < w:  # só nos w seguintes
                            linhas.append({
                                "caso": caso, "sistema": sistema, "domínio": dominio, "w": w,
                                "B": b, "resultado": "—",
                                "leitura": f"não testado (unknown em w = {desistiu[par]})",
                                "tempo (s)": None, "invariante": None, "max_unfold": None,
                            })
                        else:
                            linha = correr_spacer(sistema, dominio, w, b)
                            linhas.append({"caso": caso, **linha})
                            if linha["resultado"] == "unknown":
                                desistiu.setdefault(par, w)
                        barra.update()
    return linhas



@app.cell
def _():
    botao_spacer = mo.ui.run_button(label="Correr experiências do Spacer")
    botao_spacer
    return (botao_spacer,)


@app.cell
def _(botao_spacer):
    linhas_spacer = None
    if botao_spacer.value:
        try:
            linhas_spacer = experiencias_spacer()
            _vista_spacer = tabela(linhas_spacer)
        except NotImplementedError:
            _vista_spacer = mo.md("_Experiências por implementar (`experiencias_spacer`)._")
    else:
        _vista_spacer = mo.md("_Carrega no botão para correr as experiências._")
    _vista_spacer
    return (linhas_spacer,)


@app.cell
def _(botao_spacer):
    linhas_max_unfold = None
    if botao_spacer.value:
        _B = b_maximo(6)
        linhas_max_unfold = [
            correr_spacer(_sistema, "int", 6, _B + 1, max_unfold=_mu)
            for _sistema in ("pre", "pos") for _mu in (10, 0)
        ]
        _vista_mu = tabela(linhas_max_unfold, ["sistema", "w", "B", "max_unfold", "leitura", "tempo (s)"])
    else:
        _vista_mu = mo.md("_Carrega no botão para ver o efeito de `max_unfold`._")
    _vista_mu
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 8. Maior B em função de w — alínea 3

    **O que se pretende:**

    1. deduzir $\mathsf{B}(w)$, o maior valor para o qual `error` é inacessível;
    2. confirmar a fórmula por simulação concreta para w pequenos;
    3. provar que o programa é seguro para $\mathsf{B}(w)$: para w concretos (em `BitVec`) e
       para todo o $w$ (argumento geral);
    4. provar que é inseguro para $\mathsf{B}(w)+1$, com um estado alcançável que faz overflow;
    5. (opcional) verificar o `assert` final.

    **Dedução.** Seja $m = 2^{w/2}$, de modo que $2^w = m^2$. No local `loop` vale o invariante

    $$
    t = 2r + 1 \;\wedge\; s = (r+1)^2 \;\wedge\; r^2 \le n .
    $$

    Numa iteração com $s \le n$, o corpo faz $t \leftarrow t + 2 = 2r + 3$ e a soma vale
    $s + t = (r+1)^2 + 2r + 3 = (r+2)^2$. Há overflow se e só se $(r+2)^2 \ge m^2$, isto é,
    $r + 2 \ge m$. Para lá chegar é preciso entrar no corpo com $r = m - 2$, ou seja, com
    $s = (m-1)^2 \le n$. Logo o erro é alcançável se e só se existe um input
    $n \ge (m-1)^2$, e o maior limite seguro é

    $$
    \mathsf{B}(w) \;=\; (2^{w/2} - 1)^2 .
    $$

    A força bruta (`menor_input_com_erro`) confirma: o menor input com erro é
    $1, 9, 49, 225, 961$ para $w = 2, \dots, 10$, igual a $\mathsf{B}(w)$.

    **Justificação:**

    - **O invariante é indutivo.** *Initiation:* com $r, s, t = 0, 1, 1$ vale
      $t = 1$, $s = 1$, $0 \le n$. *Induction:* depois de uma iteração, $r' = r + 1$,
      $t' = 2r + 3 = 2r' + 1$ e $s' = (r+2)^2 = (r'+1)^2$; e $r'^2 = (r+1)^2 = s \le n$
      pela guarda. *Safety:* com $n < \mathsf{B} = (m-1)^2$ e $s = (r+1)^2 \le n$, vem
      $r + 2 \le m - 1$, logo $s + t' = (r+2)^2 < m^2$: não há overflow. Em `BitVec` o
      invariante inclui ainda $r \le m - 2$ (consequência de $r^2 \le n < (m-1)^2$), para os
      quadrados não darem a volta, e escreve $r^2 \le n$ como $s - t \le n$, com as contas
      em $w$ bits.
    - **Provas.** `provar_seguro` prova as quatro condições em `BitVec` até $w = 16$ em
      cerca de 0,1 s e até $w = 32$ em cerca de 30 s; com $w = 64$ o z3 já não responde. Um
      teste para $w$ concretos não cobre todos os $w$, por isso `provar_seguro_para_todo_w`
      prova as mesmas condições em `Int` com $m$ simbólico e $\mathsf{B} = (m-1)^2$, para
      todo o $m \ge 1$, e portanto para todo o $w$ par.
    - **O contra-exemplo é alcançável.** Com o limite $\mathsf{B}+1$, o input
      $n = \mathsf{B}(w)$ é admissível. `provar_inseguro` executa o programa a partir desse
      input e verifica que cada passo do traço satisfaz a aresta correspondente de
      `transicoes`, desde `system` até `error`. Para $w = 8$: $n = 225$, a última entrada no
      corpo tem $r = 14$ e $s = 225$, e a soma $225 + 31 = 256$ transborda.
    - **$r + 1$ e $t + 2$ não transbordam.** Enquanto o ciclo corre, $r \le m - 2$ e
      $t + 2 = 2r + 3 \le 2m - 1 < m^2$ (para $m \ge 2$), muito abaixo de $2^w$. As duas
      provas verificam isto como quarta condição. É isto que torna o modelo `Int` fiel ao de
      $w$ bits.
    - **O `assert`.** À saída do ciclo, $n < s = (r+1)^2$ e o invariante dá $r^2 \le n$, logo
      $r^2 \le n < (r+1)^2$. `verificar_assert` prova-o em `BitVec` e em `Int` até $w = 16$
      em menos de 0,2 s.
    """)
    return


@app.function
def executar_concreto(n, w):
    # Corre o programa a sério, com números concretos de w bits (o simulador).
    # Diz se acabou bem (e a raiz) ou em erro (e o estado do overflow).
    """Executa o programa com aritmética de w bits.

    Devolve ("stop", r, iterações) ou ("error", (n, r, s, t), iterações).
    """
    M = 2 ** w
    r, s, t = 0, 1, 1
    iteracoes = 0
    while s <= n:
        r, t = (r + 1) % M, (t + 2) % M  # body, em w bits
        iteracoes += 1
        if s + t >= M:  # soma: overflow, com o t já atualizado
            return "error", (n, r, s, t), iteracoes
        s = s + t
    return "stop", r, iteracoes


@app.function
def menor_input_com_erro(w):
    # Força bruta: experimenta todos os n e devolve o primeiro que dá erro.
    """Menor n em [0, 2^w) para o qual executar_concreto termina em erro (força bruta),
    ou None se não houver."""
    for n in range(2 ** w):
        if executar_concreto(n, w)[0] == "error":
            return n
    return None


@app.function
def transicao_ciclo(dominio, w, b):
    # Junta as setas de uma volta inteira do ciclo (loop -> body -> soma -> loop)
    # numa só fórmula, e também a volta que acaba em erro e a saída.
    """Transições do ciclo inteiro (de loop a loop), em z3, compondo as arestas de transicoes
    com estados intermédios, como a regra da composição da ficha 11.

    Devolve um dicionário com "passo" (loop → body → soma → loop), "erro"
    (loop → body → soma → error), "saida" (loop → stop), "entrada" (system → loop) e os
    estados "x" (antes) e "x3" (depois). As variáveis intermédias ficam livres.
    "variaveis": as 16 variáveis dos quatro estados, para os ForAll das CHCs.
    """
    ops = ops_dominio("z3", dominio, w)
    x, x1, x2, x3 = (declarar_estado("z3", dominio, w, suf) for suf in ("", "1", "2", "3"))
    T01 = transicoes(ops, x, x1, b)
    T12 = transicoes(ops, x1, x2, b)
    T23 = transicoes(ops, x2, x3, b)
    T03 = transicoes(ops, x, x3, b)  # arestas de um só passo: o resultado fica em x3
    return {
        "passo": z3.And(T01[("loop", "body")], T12[("body", "soma")], T23[("soma", "loop")]),
        "erro": z3.And(T01[("loop", "body")], T12[("body", "soma")], T23[("soma", "error")]),
        "saida": T03[("loop", "stop")],
        "entrada": T03[("system", "loop")],
        "x": x,
        "x3": x3,
        "variaveis": [v for estado in (x, x1, x2, x3) for v in estado.values()],
    }



@app.function
def b_maximo(w):
    # A fórmula do maior B seguro: B(w) = (2^(w/2) - 1)^2 (225 para w = 8).
    """Maior B (em função de w) para o qual o local `error` é inacessível."""
    return (2 ** (w // 2) - 1) ** 2


@app.function
def invariante(ops, x, b):
    # O invariante do ciclo: t = 2r + 1, s = (r+1)^2 e r^2 <= n.
    # Em BitVec limita também r, para os quadrados não darem a volta.
    """Invariante candidato do local `loop` sobre o estado x, para o limite b."""
    n, r, s, t = x["n"], x["r"], x["s"], x["t"]
    if z3.is_bv_sort(ops["tipo"]):
        # BitVec: com r <= 2^(w/2) - 2, os quadrados (r+1)^2 <= (2^(w/2) - 1)^2 < 2^w
        # não dão a volta e as contas ficam em w bits (mais rápido do que 2w bits)
        w = ops["tipo"].size()
        limite = ops["const"](2 ** (w // 2) - 2)
        # r^2 <= n escrito como s - t <= n (s - t = r^2): um produto a menos para o solver
        relacoes = z3.And(z3.ULE(r, limite), t == 2 * r + 1,
                          s == (r + 1) * (r + 1), z3.ULE(s - t, n))
    else:
        relacoes = z3.And(r >= 0, t == 2 * r + 1, s == (r + 1) * (r + 1), s - t <= n)
    return z3.And(ops["input"](n, b), relacoes)


@app.function
def provar_seguro(w, b, dominio="bv"):
    # Prova que o programa é seguro para um w concreto: o invariante vale no início,
    # mantém-se em cada volta e impede o overflow.
    """Verifica, com `valido`, que o invariante satisfaz initiation, induction e safety
    para w e b concretos, e que r + 1 e t + 2 não transbordam.
    Devolve um dicionário condição -> True/False/None."""
    ops = ops_dominio("z3", dominio, w)
    ciclo = transicao_ciclo(dominio, w, b)
    x, x3 = ciclo["x"], ciclo["x3"]
    inv, inv3 = invariante(ops, x, b), invariante(ops, x3, b)
    um, dois = ops["const"](1), ops["const"](2)
    condicoes = {
        "initiation": z3.Implies(ciclo["entrada"], inv3),
        "induction": z3.Implies(z3.And(inv, ciclo["passo"]), inv3),
        "safety": z3.Not(z3.And(inv, ciclo["erro"])),
        # torna o modelo Int fiel ao de w bits: estas somas nunca dão a volta
        "sem overflow em r+1 e t+2": z3.Implies(
            z3.And(inv, ops["le"](x["s"], x["n"])),
            z3.And(z3.Not(ops["overflow"](x["r"], um)), z3.Not(ops["overflow"](x["t"], dois)))),
    }
    return {nome: valido(formula)[0] for nome, formula in condicoes.items()}



@app.function
def provar_seguro_para_todo_w():
    # A mesma prova, mas para qualquer w: usa 2^w = m*m com m simbólico.
    """Argumento para todo o w (em Int, com 2^w simbólico): como w é par, 2^w = m * m com
    m = 2^(w/2), e B = (m - 1)^2. Prova para todo o m >= 1 (mais forte do que o pedido).
    Devolve um dicionário condição -> True/False/None."""
    m, n, r, s, t, n3, r3, s3, t3 = z3.Ints("m n r s t n3 r3 s3 t3")
    M, B = m * m, (m - 1) * (m - 1)

    # o invariante reescrito à mão (m simbólico, ops precisa de um w concreto):
    # tem de coincidir com `invariante`
    def inv(n, r, s, t):
        return z3.And(0 <= n, n < B, r >= 0, t == 2 * r + 1, s == (r + 1) * (r + 1), s - t <= n)

    entrada = z3.And(0 <= n, n < B, n3 == n, r3 == 0, s3 == 1, t3 == 1)
    passo = z3.And(s <= n, r3 == r + 1, t3 == t + 2, z3.Not(s + t3 >= M), s3 == s + t3, n3 == n)
    condicoes = {
        "initiation": z3.Implies(entrada, inv(n3, r3, s3, t3)),
        "induction": z3.Implies(z3.And(inv(n, r, s, t), passo), inv(n3, r3, s3, t3)),
        "safety": z3.Not(z3.And(inv(n, r, s, t), s <= n, s + (t + 2) >= M)),
        "sem overflow em r+1 e t+2": z3.Implies(z3.And(inv(n, r, s, t), s <= n),
                                                z3.And(r + 1 < M, t + 2 < M)),
    }
    return {nome: valido(z3.Implies(m >= 1, formula))[0] for nome, formula in condicoes.items()}


@app.function
def provar_inseguro(w, b, k_max=K_MAX):
    # Mostra que com B+1 o programa falha: encontra o input e o caminho completo
    # até ao erro, e confirma cada passo contra as transições.
    """Mostra que com o limite b há um estado alcançável que faz overflow.
    Devolve {"inseguro": True | None, "n": int | None, "traço": list | None};
    "inseguro" é None quando nada foi detetado até k_max (inconclusivo, não seguro).
    Lança RuntimeError se o traço concreto não respeitar transicoes (erro no código)."""
    deteccao = detetar_inseguro(w, b, k_max)  # simbólico, já validado
    if not deteccao["inseguro"]:  # não encontrar um erro não prova que é seguro
        return {"inseguro": None, "n": None, "traço": None}
    n, M = deteccao["n"], 2 ** w

    # traço concreto: (local, (n, r, s, t)) em cada local por onde passa
    r, s, t = 0, 1, 1
    traco = [("system", (n, 0, 0, 0)), ("loop", (n, r, s, t))]
    while s <= n:
        traco.append(("body", (n, r, s, t)))
        r, t = (r + 1) % M, (t + 2) % M
        traco.append(("soma", (n, r, s, t)))
        if s + t >= M:
            traco.append(("error", (n, r, s, t)))
            break
        s = s + t
        traco.append(("loop", (n, r, s, t)))

    # valida o traço contra o modelo: cada passo satisfaz a aresta de transicoes
    ops = ops_dominio("z3", "bv", w)
    x, x1 = declarar_estado("z3", "bv", w), declarar_estado("z3", "bv", w, "'")
    T = transicoes(ops, x, x1, b)
    valido_no_modelo = traco[-1][0] == "error"
    for (origem, antes), (destino, depois) in zip(traco, traco[1:]):
        pares = [(x[v], ops["const"](a)) for v, a in zip("nrst", antes)]
        pares += [(x1[v], ops["const"](d)) for v, d in zip("nrst", depois)]
        if not z3.is_true(z3.simplify(z3.substitute(T[(origem, destino)], *pares))):
            valido_no_modelo = False
    if not valido_no_modelo:  # erro no modelo ou no simulador: não se pode ler como «seguro»
        raise RuntimeError(f"o traço para n = {n} não respeita transicoes (w = {w}, b = {b})")
    return {"inseguro": True, "n": n, "traço": traco}



@app.function
def verificar_assert(w, b, dominio="bv"):
    # Prova o assert final: quando o ciclo acaba, r é mesmo a raiz de n.
    """(Opcional) Verifica que à saída do ciclo vale r^2 <= n < (r+1)^2.
    Devolve True/False/None."""
    ops = ops_dominio("z3", dominio, w)
    ciclo = transicao_ciclo(dominio, w, b)
    inv = invariante(ops, ciclo["x"], b)
    return valido(z3.Implies(z3.And(inv, ciclo["saida"]), pos_condicao(dominio, w, ciclo["x3"])))[0]



@app.cell
def _():
    def _todas(valores):  # True se todas True; False se alguma False; None se alguma inconclusiva
        valores = list(valores)
        return False if False in valores else (None if None in valores else True)

    try:
        linhas_b = [
            {
                "w": _w,
                "menor n com erro": menor_input_com_erro(_w),
                "B(w)": b_maximo(_w),
                "seguro com B": _todas(provar_seguro(_w, b_maximo(_w)).values()),
                "inseguro com B+1": provar_inseguro(_w, b_maximo(_w) + 1)["inseguro"],
            }
            for _w in (2, 4, 6, 8, 10)
        ]
        _vista_b = tabela(linhas_b)
    except NotImplementedError:
        linhas_b = None
        _vista_b = mo.md("_Secção 8 por implementar._")
    _vista_b
    return (linhas_b,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 9. Terminação — alínea 4

    ### 9.1 Função de ranking codificada em CHCs

    **O que se pretende:** escolher $V(n, r, s, t)$ e codificar em CHCs que, em cada iteração
    do ciclo que não termina em erro, $V \ge 0$ e $V$ decresce estritamente, deixando o Spacer
    encontrar o invariante de que precisa.

    $$
    V(n,r,s,t) \;=\; n - s \;\;\text{em Int},
    \qquad
    V(n,r,s,t) \;=\; 2^w - 1 - s \;\;\text{em BitVec}.
    $$

    ### 9.2 Look-aheads

    **O que se pretende:** com `stop ≡ True` e `error ≡ False` (como no Exercício 5 da ficha 11),
    provar que todos os inputs admissíveis chegam a `stop` em no máximo $k$ desdobramentos, e
    encontrar o menor $k$.

    **Justificação:**

    - **Porque $V$ decresce.** Numa iteração que volta a `loop`, $s' = s + t'$ sem overflow, e
      $t' \ge 1$; logo $s' > s$, e qualquer $V$ da forma «constante menos $s$» decresce. O
      Spacer só precisa de descobrir $t \ge 1$ como invariante (é o que encontra em `Int`).
    - **`Int`:** no início de uma iteração $s \le n$, logo $V = n - s \ge 0$; e
      $V' = n - s' < V$.
    - **`BitVec`:** $n - s$ não serve. Na última iteração o novo $s$ passa de $n$, e $n - s'$
      dá a volta para um valor enorme, que não é menor do que o anterior. $V = 2^w - 1 - s$
      (o complemento `~s`) é sempre $\ge 0$ sem sinal e nunca dá a volta, e como $s' > s$
      sem overflow, $V' < V$.
    - **Terminar em `error` conta como terminar:** o programa para. As CHCs de ranking só
      exigem o decréscimo nas iterações que voltam a `loop`; uma iteração que termina em erro
      não volta, por isso não é restringida.
    - **Resultados.** As CHCs de ranking são `sat` em todos os $w$ testados, nos dois domínios,
      em menos de 0,6 s (e até $w = 32$ nos testes). Com $V = s$, que cresce, dão `unsat`.
      O menor look-ahead é $k = 2^{w/2} - 1$ ($k = 1, 3, 7, 15, 31, 63$ para
      $w = 2, \dots, 12$), um a mais do que o maior número de iterações do simulador, e demora
      de 0,4 s a 2 s.
    - **Técnica principal: o ranking.** O seu custo quase não cresce com $w$, porque o
      invariante de que precisa ($t \ge 1$) não depende de $w$. O look-ahead precisa de
      $k = 2^{w/2} - 1$ desdobramentos, que duplicam a cada 2 bits: com `K_MAX = 64` só chega
      até $w = 12$. Serve como confirmação independente para $w$ pequenos.
    """)
    return


@app.function
def funcao_ranking(ops, x):
    # A função de ranking V: um valor que desce em cada volta e não pode descer
    # para sempre (Int: n - s; BitVec: 2^w - 1 - s).
    """Expressão da função de ranking V sobre o estado x.
    s cresce estritamente em cada iteração (t >= 1) e n nunca muda.
    - Int: V = n - s; numa iteração entra-se com s <= n, por isso V >= 0.
    - BitVec: V = (2^w - 1) - s (o complemento de s), que nunca dá a volta e é sempre >= 0
      sem sinal; n - s daria a volta na última iteração, em que o novo s já passa de n."""
    if z3.is_bv_sort(ops["tipo"]):
        return ~x["s"]  # = 2^w - 1 - s
    return x["n"] - x["s"]


@app.function
def chc_ranking(dominio, w, b, ranking=funcao_ranking):
    # CHCs da terminação: o Spacer procura um invariante com o qual V desce
    # em todas as voltas do ciclo.
    """CHCs (z3) com um invariante desconhecido no local `loop` e a condição de ranking.
    Devolve (lista de CHCs, invariante aplicado às variáveis de estado)."""
    ops = ops_dominio("z3", dominio, w)
    ciclo = transicao_ciclo(dominio, w, b)
    x, x3 = ciclo["x"], ciclo["x3"]
    tipo = ops["tipo"]
    inv = z3.Function("Inv_rank", tipo, tipo, tipo, tipo, z3.BoolSort())
    v0, v3 = ranking(ops, x), ranking(ops, x3)
    decresce = z3.And(ops["le"](ops["const"](0), v0), ops["lt"](v3, v0))  # sem sinal em BitVec

    def para_todo(corpo, cabeca):  # inclui as variáveis dos estados intermédios
        return z3.ForAll(ciclo["variaveis"], z3.Implies(corpo, cabeca))

    clausulas = [
        para_todo(ciclo["entrada"], inv(*x3.values())),
        para_todo(z3.And(inv(*x.values()), ciclo["passo"]), inv(*x3.values())),
        para_todo(z3.And(inv(*x.values()), ciclo["passo"], z3.Not(decresce)), z3.BoolVal(False)),
    ]
    return clausulas, inv(*x.values())



@app.function
def termina_lookahead(w, k, b, erro_termina=False):
    # Verifica se todos os inputs acabam em no máximo k voltas do ciclo.
    """Verifica (pySMT) se todos os n em [0, b) chegam a `stop` em k desdobramentos;
    com `erro_termina`, chegar a `error` também conta.

    Devolve (válido, contra-exemplo n ou None, tempo)."""
    ops = ops_dominio("pysmt", "bv", w)
    x = declarar_estado("pysmt", "bv", w)
    inicio = time.perf_counter()
    L = wp_loop(k, Bool(erro_termina), Bool(True), w).substitute(estado_inicial(ops, x))
    with Solver(name=SOLVER) as solver:  # validade: a negação não pode ter solução
        solver.add_assertion(And(ops["input"](x["n"], b), Not(L)))
        if solver.solve():
            n = solver.get_value(x["n"]).constant_value()
            return False, n, time.perf_counter() - inicio
    return True, None, time.perf_counter() - inicio



@app.function
def lookahead_minimo(w, b, k_max=K_MAX):
    # Procura o menor k com que todos os inputs acabam (o look-ahead mínimo).
    """Menor k <= k_max para o qual termina_lookahead é válido, ou None."""
    ops = ops_dominio("pysmt", "bv", w)
    x = declarar_estado("pysmt", "bv", w)
    inicio = estado_inicial(ops, x)
    # todas as aproximações de uma vez; com stop ≡ True só crescem: o primeiro k válido é o mínimo
    aproximacoes = iterar_transformador(
        transformador_loop(Bool(False), Bool(True), w), Bool(False), k_max)
    for k in range(1, k_max + 1):
        with Solver(name=SOLVER) as solver:
            solver.add_assertion(And(ops["input"](x["n"], b), Not(aproximacoes[k].substitute(inicio))))
            if not solver.solve():
                return k
    return None



@app.cell
def _():
    botao_terminacao = mo.ui.run_button(label="Correr a terminação")
    botao_terminacao
    return (botao_terminacao,)


@app.cell
def _(botao_terminacao):
    linhas_terminacao = None
    if botao_terminacao.value:
        linhas_terminacao = []
        for _w in W_EXPERIENCIAS:
            for _dom in DOMINIOS:
                _res, _modelo, _tempo = solve_horn(chc_ranking(_dom, _w, b_maximo(_w))[0])
                linhas_terminacao.append({
                    "w": _w, "domínio": _dom, "técnica": "ranking (CHC)",
                    "resultado": str(_res), "tempo (s)": round(_tempo, 2),
                })
            _inicio = time.perf_counter()
            _k = lookahead_minimo(_w, b_maximo(_w))
            linhas_terminacao.append({
                "w": _w, "domínio": "bv", "técnica": "look-ahead",
                "resultado": f"k = {_k}" if _k is not None else f"não determinado até k = {K_MAX}",
                "tempo (s)": round(time.perf_counter() - _inicio, 2),
            })
        _vista_term = tabela(linhas_terminacao)
    else:
        _vista_term = mo.md("_Carrega no botão para correr a terminação._")
    _vista_term
    return (linhas_terminacao,)


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 10. Resultados

    Tabela gerada a partir das execuções das secções 4, 7, 8 e 9. As linhas do Spacer só
    aparecem depois de carregar no botão da secção 7.

    **Comentário.** Com os dois botões, a tabela tem 66 linhas que conferem, nenhuma
    contrária ao esperado e 31 sem resposta. A coluna «confere» compara cada resultado com o
    esperado a partir de $\mathsf{B}(w)$ (secção 8): seguro com $\mathsf{B}$, inseguro com
    $\mathsf{B}+1$, ranking `sat` e look-ahead com um $k$.

    - **Secção 4:** a deteção iterativa encontra o erro com $\mathsf{B}+1$ e não o encontra com
      $\mathsf{B}$, o que confirma $\mathsf{B}(8) = 225$ por uma técnica diferente.
    - **Secção 7:** todas as respostas do Spacer coincidem com o esperado; as 31 linhas sem
      resposta são todas daqui (timeout ou casos saltados pela poda) e mostram os limites da
      secção 7, não erros.
    - **Secção 8:** para $w = 2, \dots, 10$, a fórmula coincide com a força bruta, e as provas
      de segurança e de insegurança confirmam-na.
    - **Secção 9:** o ranking e o look-ahead confirmam a terminação em todos os $w$.

    Como as quatro técnicas são independentes e concordam, um erro na fórmula de
    $\mathsf{B}(w)$ ou no modelo apareceria como ✗.
    """)
    return


@app.function
def resumir_resultados(deteccao_wp, linhas_spacer, linhas_b, linhas_terminacao):
    # Junta os resultados das secções 4, 7, 8 e 9 numa só tabela e marca
    # cada um com ✓ (como esperado), ✗ (contrário) ou — (sem resposta).
    """Junta os resultados das secções 4, 7, 8 e 9 numa única lista de linhas com as colunas
    secção, experiência, parâmetros, resultado, confere e tempo. Ignora as partes que forem None.

    «confere»: "✓" se o resultado é o esperado, "✗" se é o contrário (erro no código) e
    "—" se não há resposta (limite do solver, caso não testado). O esperado usa b_maximo.
    """
    def linha(seccao, experiencia, parametros, resultado, confere, tempo=None):
        return {"secção": seccao, "experiência": experiencia, "parâmetros": parametros,
                "resultado": resultado, "confere": confere, "tempo (s)": tempo}

    def texto(valor, frase):  # True → frase, False → «não …», None → inconclusivo
        return frase if valor else (f"{frase}: inconclusivo" if valor is None else f"não {frase}")

    linhas = []

    if deteccao_wp is not None:  # secção 4: wp iterativo
        for l in deteccao_wp:
            b, inseguro = l.get("B"), l.get("inseguro")
            if inseguro:
                resultado = f"inseguro (k = {l.get('k')}, n = {l.get('n')})"
            else:
                resultado = f"nada detetado até k = {K_MAX}"
            esperado = b > b_maximo(W)
            linhas.append(linha("4", "wp iterativo (ficha 11)", f"bv, w = {W}, B = {b}", resultado,
                                "✓" if bool(inseguro) == esperado else "✗"))

    if linhas_spacer is not None:  # secção 7: Spacer
        for l in linhas_spacer:
            caso, leitura = l.get("caso"), l.get("leitura")
            esperado = "seguro" if caso == "B" else "inseguro"
            if leitura in ("seguro", "inseguro"):
                confere = "✓" if leitura == esperado else "✗"
            else:  # inconclusivo ou não testado (poda)
                confere = "—"
            linhas.append(linha("7", f"Spacer, sistema {l.get('sistema')}",
                                f"{l.get('domínio')}, w = {l.get('w')}, {caso} = {l.get('B')}",
                                leitura, confere, l.get("tempo (s)")))

    if linhas_b is not None:  # secção 8: maior B
        for l in linhas_b:
            w, bw, bruta = l.get("w"), l.get("B(w)"), l.get("menor n com erro")
            seguro, inseguro = l.get("seguro com B"), l.get("inseguro com B+1")
            resultado = (f"B(w) = {bw}, força bruta = {bruta}, "
                         f"{texto(seguro, 'seguro com B')}, {texto(inseguro, 'inseguro com B+1')}")
            # um erro certo (fórmula diferente da força bruta ou prova contrária) pesa mais
            # do que uma prova inconclusiva
            if bw != bruta or seguro is False or inseguro is False:
                confere = "✗"
            elif seguro is None or inseguro is None:
                confere = "—"
            else:
                confere = "✓"
            linhas.append(linha("8", "maior B", f"w = {w}", resultado, confere))

    if linhas_terminacao is not None:  # secção 9: terminação
        for l in linhas_terminacao:
            resultado = str(l.get("resultado"))
            if resultado == "sat" or resultado.startswith("k = "):
                confere = "✓"
            elif resultado == "unsat":  # a função de ranking não serve: erro
                confere = "✗"
            else:  # unknown ou «não determinado»
                confere = "—"
            linhas.append(linha("9", l.get("técnica"), f"{l.get('domínio')}, w = {l.get('w')}",
                                resultado, confere, l.get("tempo (s)")))

    return linhas


@app.cell
def _(deteccao_wp, linhas_b, linhas_spacer, linhas_terminacao):
    _linhas = resumir_resultados(deteccao_wp, linhas_spacer, linhas_b, linhas_terminacao)
    _n = {c: sum(l["confere"] == c for l in _linhas) for c in ("✓", "✗", "—")}
    mo.vstack([
        mo.md(f"**{_n['✓']}** conferem · **{_n['✗']}** contrários ao esperado · **{_n['—']}** sem resposta"),
        tabela(_linhas),
    ])
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 11. Conclusão

    - **Alínea 1:** o CFA tem seis locais (`system`, `loop`, `body`, `soma`, `stop`, `error`),
      com a guarda de overflow isolada em `soma`. A iteração das definições recursivas (ficha 11)
      deteta o erro com $\mathsf{B}+1$ ($w = 8$: $k = 15$, $n = 225$) e não o encontra com
      $\mathsf{B}$; como todas as execuções terminam em 15 desdobramentos, este resultado é
      exato.
    - **Alínea 2:** os dois sistemas de CHCs dão sempre a mesma resposta quando respondem, e
      coincidem com o esperado (nenhum ✗ na secção 10). O sistema orientado às pré-condições é o
      mais robusto: em `BitVec` responde até $w = 10$ (cerca de 24 s) e em `Int` até $w = 8$.
      O orientado às pós-condições já dá `unknown` em `BitVec` com $w = 6$, e em `Int` responde
      até $w = 8$; com o `assert` (`pos_assert`), fica inconclusivo em $w = 6$ nos dois domínios.
      O limite vem do invariante de que o Spacer precisa, $s = (r+1)^2$: é não linear em `Int`,
      e em `BitVec` o custo cresce com o número de bits. Com `max_unfold = 10`, o Spacer nem
      chega aos contra-exemplos de $w = 6$.
    - **Alínea 3:** $\mathsf{B}(w) = (2^{w/2} - 1)^2$, confirmado por força bruta para
      $w = 2, \dots, 10$. O invariante $t = 2r + 1 \wedge s = (r+1)^2 \wedge r^2 \le n$
      prova a segurança com $\mathsf{B}(w)$ em `BitVec` até $w = 32$ e, com $2^w = m^2$
      simbólico, para todo o $w$ par. Com $\mathsf{B}(w)+1$, o input $n = \mathsf{B}(w)$ dá
      um traço concreto até `error`, validado contra as transições. O `assert` final também é
      provado a partir do invariante (`verificar_assert`, até $w = 16$ em menos de 0,2 s).
    - **Alínea 4:** a função de ranking é $V = n - s$ em `Int` e $V = 2^w - 1 - s$ em
      `BitVec`, onde $n - s$ daria a volta na última iteração. As CHCs de ranking são `sat`
      para todos os $w$ testados em menos de 1 s, e o Spacer só precisa de um invariante
      simples (em `Int`, $t \ge 1$). Os look-aheads confirmam a terminação com
      $k = 2^{w/2} - 1$ ($k = 1, 3, 7, 15, 31, 63$ para $w = 2, \dots, 12$), um a mais do que
      o maior número de iterações do simulador.
    - **Limitações:** o Spacer deixa de responder a partir de $w = 6$ a $12$, consoante o
      sistema e o domínio, e a poda nas experiências assume que um `unknown` não melhora com
      $w$ maior. O custo dos look-aheads e da deteção iterativa cresce exponencialmente com
      $w$, porque o número de iterações é $2^{w/2} - 1$. A prova para todo o $w$ usa um
      invariante escrito à mão, que tem de coincidir com o de `invariante`. A fidelidade do
      modelo `Int` depende da prova de que $r + 1$ e $t + 2$ não transbordam.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 12. Uso de ferramentas LLM

    Ferramenta usada: Claude. Link da conversa: <https://claude.ai/share/afecc884-5c83-416a-863f-9498b33d8baa>.

    A correspondência entre funções e registos está na tabela abaixo; os registos estão no
    apêndice `apendice_conversas.md` (secção 13). Cada função foi guiada num registo (como
    fazer) e revista no seguinte, quando o seu código foi enviado; por isso a coluna «Registo»
    tem, em geral, dois números.

    | Função no código | Registo | Contributo |
    | --- | --- | --- |
    | Estrutura do projeto | 1 | Esqueleto do notebook, do ficheiro de testes e do apêndice: secções, assinaturas e docstrings, sem soluções |
    | `solve_horn` | 2, 3 | Guia a partir do `solve_horn` do CHC.ipynb (timeout, `max_unfold`, devolver o tempo) e revisão |
    | `vc_gen` | 2, 3 | Guia a partir do `vc_gen` do CHC.ipynb (initiation, induction, safety) e revisão |
    | `valido` | 2, 3 | Guia (validade pela negação, contra-exemplo, `unknown`) e revisão |
    | `iterar_transformador` | 3, 4 | Guia a partir do Exercício 3 da ficha 11 e revisão |
    | `chc_para_texto` | 3, 4 | Guia e revisão (linha em branco entre cláusulas) |
    | `tabela` | 3, 4 | Guia (conversão dos valores z3 para texto, sem paginação) e revisão |
    | `ops_dominio` | 4, 5 | Guia (operações sem sinal em BitVec, overflow, input) e revisão; as operações lógicas foram acrescentadas depois |
    | `declarar_estado` | 4, 5 | Guia (nomes com domínio e w no pySMT) e revisão |
    | `transicoes` | 4, 5 | Guia (uma fórmula por aresta, com o `t` já atualizado na guarda de overflow) e revisão |
    | `desenhar_cfa` | 5, 6 | Estrutura sugerida (diagrama Mermaid com as mesmas arestas de `transicoes`) e revisão |
    | `transformador_loop` | 5, 6 | Função auxiliar sugerida no guia (um desdobramento das definições recursivas) e revisão |
    | `wp_loop` | 5, 6 | Guia (aproximações a partir de `loop_0 = False`) e revisão |
    | `system_k` | 5, 6 | Guia (input admissível e substituição do estado inicial) e revisão |
    | `detetar_inseguro` | 5, 6 | Guia (Exercício 3 da ficha 11; aproximações calculadas uma só vez) e revisão |
    | `chc_pre` | 6, 7 | Estrutura do sistema orientado às pré-condições (uma cláusula por aresta, sem `stop`) e revisão |
    | `pos_condicao` | 7, 8 | Função auxiliar sugerida no guia (contas em 2w bits em BitVec) e revisão |
    | `chc_pos` | 7, 8 | Estrutura do sistema orientado às pós-condições e da cláusula do `assert`, e revisão |
    | `correr_spacer` | 8, 9 | Guia (leitura de sat/unsat/unknown nos três sistemas) e revisão |
    | `experiencias_spacer` | 8, 9 | Guia (barra de progresso, poda de casos `unknown`) e revisão; a poda foi corrigida |
    | `executar_concreto` | 8, 9 | Guia (simulador em w bits) e revisão; acrescentado `% M` em `r` e `t` |
    | `menor_input_com_erro` | 8, 9 | Guia (força bruta) e revisão |
    | `b_maximo` | 9, 10 | Guia para deduzir a fórmula a partir do invariante, confirmada por força bruta |
    | `invariante` | 9, 10 | Guia e revisão; a forma final (r limitado, contas em w bits) veio da revisão |
    | `transicao_ciclo` | 9, 10 | Função auxiliar sugerida no guia (composição das arestas do ciclo); a chave `variaveis` veio da revisão |
    | `provar_seguro` | 9, 10 | Guia (initiation, induction, safety e as somas sem overflow) e revisão |
    | `provar_seguro_para_todo_w` | 9, 10 | Guia (2^w = m^2 com m simbólico) e revisão |
    | `provar_inseguro` | 9, 10 | Guia (traço concreto validado contra `transicoes`) e revisão; `k_max` veio da revisão |
    | `verificar_assert` | 9, 10 | Guia (invariante e saída implicam a pós-condição) e revisão |
    | `estado_inicial` | 10, 11 | Função auxiliar sugerida no guia (evita repetir a substituição) e revisão |
    | `funcao_ranking` | 10, 11 | Guia (pensar na variável que cresce sempre e no cuidado com BitVec) e revisão |
    | `chc_ranking` | 10, 11 | Estrutura das três cláusulas de ranking sem `vc_gen`, e revisão |
    | `termina_lookahead` | 10, 11 | Guia (Exercício 5 da ficha 11, com stop ≡ True) e revisão |
    | `lookahead_minimo` | 10, 11 | Guia (aproximações calculadas uma só vez, primeiro k válido) e revisão |
    | `resumir_resultados` | 11 | Guia (formato comum das linhas e a coluna «confere», proposta no guia) |
    | Testes (`test_raiz_quadrada.py`) | 1, 12 | Estrutura (Registo 1); o ficheiro final, com 46 testes em 8 classes e testes de mutação, foi escrito pelo LLM (Registo 12), a partir dos testes indicados em cada guia |

    ### Diferenças entre a conversa e o código final

    Alterações em relação à estrutura inicial (Registo 1) e às sugestões dos guias, e porquê:

    - **Funções novas:** `transformador_loop`, `pos_condicao`, `transicao_ciclo` e
      `estado_inicial` não estavam na estrutura inicial. Foram acrescentadas para não repetir
      código: o desdobramento das definições é usado em `wp_loop`, `detetar_inseguro` e
      `lookahead_minimo`; a pós-condição em `chc_pos` e `verificar_assert`; o ciclo composto
      em `provar_seguro`, `verificar_assert` e `chc_ranking`; o estado inicial em `system_k`,
      `detetar_inseguro` e na terminação.
    - **Parâmetros novos:** `k_max` em `provar_inseguro` (com `K_MAX = 64` não deteta o erro
      a partir de $w = 14$, e passa a devolver `None`, inconclusivo, em vez de `False`);
      `dominio` em `verificar_assert`; `ranking` em `chc_ranking`, para testar que uma
      função errada dá `unsat`.
    - **`ops_dominio`:** tem também `igual`, `e`, `nao` e `verdade`, para `transicoes` ser
      escrita uma só vez e servir ao pySMT e ao z3.
    - **Sistema `pos_assert`:** acrescentado a `SISTEMAS`, para correr com o Spacer a variante
      de `chc_pos` com o `assert`.
    - **Poda em `experiencias_spacer`:** um par (domínio, sistema) que dá `unknown` não é corrido
      nos $w$ seguintes. A primeira versão também saltava o caso $\mathsf{B}+1$ do mesmo $w$, e
      foi corrigida.
    - **Invariante:** a primeira versão em `BitVec` calculava os quadrados em $w$ bits, que
      davam a volta, e a prova falhava. As contas em $2w$ bits funcionavam, mas eram lentas.
      A versão final limita $r \le 2^{w/2} - 2$, faz as contas em $w$ bits e escreve
      $r^2 \le n$ como $s - t \le n$; com $w = 32$ passou de cerca de 107 s para 29 s.
    - **Função de ranking:** a primeira escolha, $V = n - r$, dava `unknown` (em `BitVec` a
      partir de $w = 8$, em `Int` a partir de $w = 12$). A versão final usa $s$, que cresce
      sempre: $n - s$ em `Int` e $2^w - 1 - s$ em `BitVec`, onde $n - s$ daria a volta na
      última iteração.
    - **`provar_inseguro`:** se o traço concreto não respeitar `transicoes`, lança um erro em
      vez de devolver `False`, que se leria como «seguro».
    - **Células:** `B` no `app.setup` passou da fórmula provisória $2^W$ para
      $(2^{W/2} - 1)^2$; a coluna «seguro com B» da secção 8 dá `None` quando uma prova é
      inconclusiva (antes `all()` dava `False`); a secção 9 mede o tempo do look-ahead; a
      secção 10 ganhou a coluna «confere» e uma linha de resumo.
    - **«confere» da secção 8:** a primeira versão dava «—» sempre que uma prova era
      inconclusiva, mesmo com $\mathsf{B}(w)$ diferente da força bruta. A comparação com a força
      bruta não depende do solver, por isso um erro nela passou a dar «✗» primeiro (apanhado pelo
      teste `test_maior_b`).
    - **Imports e estrutura:** faltavam `Bool` e `GE` no `app.setup`, e o Marimo tinha posto 17
      funções dentro de células. Foram passadas a `@app.function`, para poderem ser importadas
      pelos testes.
    """)
    return


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    ## 13. Apêndice
    """)
    return


@app.cell
def _():
    _caminho = Path(mo.notebook_dir() or ".") / "apendice_conversas.md"
    if _caminho.exists():
        _vista_apendice = mo.md(_caminho.read_text(encoding="utf-8"))
    else:
        _vista_apendice = mo.md(f"_Ficheiro `{_caminho.name}` não encontrado._")
    _vista_apendice
    return


if __name__ == "__main__":
    app.run()
