import marimo

__generated_with = "0.16.5"
app = marimo.App()


@app.cell
def _():
    import marimo as mo
    import itertools
    import time
    import z3
    return itertools, mo, time, z3


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    # TP3 — Exercício 1: exclusão mútua num anel com testemunho

    $N$ processos dispostos em anel partilham um único testemunho: só quem o tem entra na secção crítica e, ao sair, passa-o ao vizinho. Modelamos o protocolo como um SFOTS proposicional em Z3 e usamo-lo para comparar as técnicas de verificação de segurança do Capítulo 4.

    | alínea | o que se pede | onde está |
    |---|---|---|
    | 1 | o SFOTS, parametrizado por $N$ | `anel(N, regenera=False)` |
    | 2 | a $k$-indução do TP2 falha para $k$ pequeno | `k_inducao(S, k)` |
    | 3 | PDR do `pdr_lia.py` | `cfa_anel(S)`, `PDR`, `para_bool` |
    | 3 | interpolantes e invariantes (ficha 9) | `itp_mc(S, ...)` |
    | 3 | verificação independente dos invariantes | `e_invariante(S, inv)` |
    | 4 | variante com regeneração e traço de erro | `anel(N, regenera=True)`, `bmc(S, K)` |
    | 5 | comparação de PDR, interpolantes e Spacer | `corre_pdr`, `corre_itp`, `corre_spacer` |
    | — | testes automáticos | secção **Validação**, no fim |

    **Código do professor.** Do `pdr_lia.py` usamos `mbp`, `literais`, `conj`, `CFA`, `PDR` e `concretiza` sem mudanças; `spacer_stats` é o `spacer` do mesmo ficheiro, que passa a devolver também as estatísticas do z3. Do `chclauses.py`, o `solve_horn`, o `free_arith_vars` e o `interpolate` têm as mudanças listadas na alínea 3.

    Ao abrir, o notebook demora uns 25 s (cerca de metade são os testes da secção **Validação**). A comparação da alínea 5 só corre quando se carrega no botão.
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 1 — o SFOTS do anel

    **Estado.** O processo $i$ tem três booleanos: $w_i$ (à espera), $c_i$ (na secção crítica) e $t_i$ (tem o testemunho). `nomes(N)` dá a ordem das variáveis, `['w0', 'c0', 't0', 'w1', ...]`, e um estado é um dicionário nome → `z3.Bool`, como no `declare` do TP2.

    **O SFOTS.** `anel(N, regenera=False)` devolve $\Sigma = \langle \mathsf{X}, \mathsf{I}, \mathsf{T}, \mathsf{E}\rangle$ num dicionário `S`:

    | chave | conteúdo |
    |---|---|
    | `'N'`, `'nomes'`, `'regenera'` | número de processos, nomes das variáveis e se há a regra regenerar |
    | `'declare'` | `declare(i)` cria a cópia $\mathsf{X}_i$ das variáveis (`w0_i`, `c0_i`, ...) |
    | `'init'`, `'trans'`, `'error'` | $\mathsf{I}$, $\mathsf{T}$ e $\mathsf{E}$ como funções, para qualquer cópia das variáveis |
    | `'X'`, `'Xp'` | as cópias base $\mathsf{X}$ (`w0`, ...) e $\mathsf{X}'$ (`w0'`, ...) |
    | `'I'`, `'T'`, `'E'` | as fórmulas $\mathsf{I}(\mathsf{X})$, $\mathsf{T}(\mathsf{X},\mathsf{X}')$ e $\mathsf{E}(\mathsf{X})$ |

    As funções servem o BMC, a $k$-indução e os interpolantes, que precisam de várias cópias $\mathsf{X}_0, \dots, \mathsf{X}_k$; as fórmulas servem os testes de um só passo (`e_invariante`) e a tradução para o PDR.

    **Transição.** `trans(s, p)` é um `Or` com um ramo por processo e por regra. Cada ramo junta a guarda, o efeito e `iguais_exceto(s, p, mudam)`, que mantém o valor de tudo o que a regra não menciona, como diz o enunciado. Por isso o **sair** não mexe em $w_i$ e o **entrar** não mexe em $t_i$: quem está na secção crítica continua com o testemunho. O ramo **regenerar** só entra com `regenera=True`.

    **$N \ge 2$.** Com $N = 1$ o sucessor de $0$ seria o próprio $0$, e o sair e o passar pediriam $t_0' = \mathtt{False}$ e $t_0' = \mathtt{True}$ ao mesmo tempo.
    """
    )
    return


@app.function
def nomes(N):
    lista_nomes = []
    for i in range(N):
        lista_nomes.append('w' + str(i))
        lista_nomes.append('c' + str(i))
        lista_nomes.append('t' + str(i))
    return lista_nomes


@app.function
def nome_variante(regenera):
    """Nome da variante para as tabelas: 'regeneração' ou 'segura'."""
    if regenera:
        return 'regeneração'
    return 'segura'


@app.cell
def _(z3):
    def anel(N, regenera=False):

        assert N >= 2, 'o anel precisa de pelo menos 2 processos'
        vs = nomes(N)

        def declare(i):
            # cópia i das variáveis de estado: w0_i, c0_i, t0_i, ...
            s = {}
            for v in vs:
                s[v] = z3.Bool(v + '_' + str(i))
            return s

        def init(s):
            # todos inativos e só o processo 0 com o testemunho
            conds = []
            for i in range(N):
                conds.append(z3.Not(s['w' + str(i)]))
                conds.append(z3.Not(s['c' + str(i)]))
                if i == 0:
                    conds.append(s['t0'])
                else:
                    conds.append(z3.Not(s['t' + str(i)]))
            return z3.And(conds)

        def error(s):
            # dois processos i < j na secção crítica
            casos = []
            for i in range(N):
                for j in range(i + 1, N):
                    casos.append(z3.And(s['c' + str(i)], s['c' + str(j)]))
            return z3.Or(casos)

        def iguais_exceto(s, p, mudam):
            # as variáveis que não estão na lista mudam ficam com o mesmo valor
            conds = []
            for v in vs:
                if v not in mudam:
                    conds.append(p[v] == s[v])
            return z3.And(conds)

        def trans(s, p):

            ramos = []
            for i in range(N):
                w = 'w' + str(i)
                c = 'c' + str(i)
                t = 't' + str(i)
                t_seg = 't' + str((i + 1) % N)      # testemunho do vizinho seguinte (% é o resto da divisão)

                inativo = z3.And(z3.Not(s[w]), z3.Not(s[c]))
                pedir = z3.And(inativo,p[w],iguais_exceto(s, p, [w]))
                entrar = z3.And(s[w],s[t],z3.Not(p[w]),p[c],iguais_exceto(s, p, [w, c]))
                sair = z3.And(s[c],z3.Not(p[c]),z3.Not(p[t]),p[t_seg],iguais_exceto(s, p, [c, t, t_seg]))
                passar = z3.And(inativo,s[t],z3.Not(p[t]),p[t_seg],iguais_exceto(s, p, [t, t_seg]))

                ramos.append(pedir)
                ramos.append(entrar)
                ramos.append(sair)
                ramos.append(passar)

                if regenera:
                    regenerar = z3.And(s[w],z3.Not(s[t]),p[t],iguais_exceto(s, p, [t]))
                    ramos.append(regenerar)

            return z3.Or(ramos)

        X = {}
        Xp = {}
        for v in vs:
            X[v] = z3.Bool(v)
            Xp[v] = z3.Bool(v + "'")

        S = {}
        S['N'] = N
        S['nomes'] = vs
        S['regenera'] = regenera
        S['declare'] = declare
        S['init'] = init
        S['trans'] = trans
        S['error'] = error
        S['X'] = X
        S['Xp'] = Xp
        S['I'] = init(X)
        S['T'] = trans(X, Xp)
        S['E'] = error(X)
        return S
    return (anel,)


@app.cell
def _(z3):
    def ler_traco(m, traco, prop=None):
        # valores True/False de cada estado do traço no modelo m; com prop, junta a coluna 'P' (valor da propriedade)
        estados = []
        for s in traco:
            e = {}
            for v in s:
                e[v] = z3.is_true(m.eval(s[v], model_completion=True))
            if prop is not None:
                e['P'] = z3.is_true(m.eval(prop(s), model_completion=True))
            estados.append(e)
        return estados

    def descreve(S, traco):
        # regra e processo de cada passo: procura o estado seguinte entre os sucessores do atual
        passos = []
        for k in range(len(traco) - 1):
            atual = para_tuplo(S, traco[k])
            seguinte = para_tuplo(S, traco[k + 1])
            texto = '?'
            for (regra, i, t) in sucessores_py(S['N'], atual, S['regenera']):
                if t == seguinte:
                    texto = regra + ' P' + str(i)
            passos.append(texto)
        return passos

    def para_tuplo(S, estado):
        # estado (nome -> True/False, como os do ler_traco) -> tuplo na ordem de S['nomes']
        valores = []
        for v in S['nomes']:
            valores.append(estado[v])
        return tuple(valores)


    def sucessores_py(N, estado, regenera=False):
        # as regras do enunciado em Python, sem z3: lista de (regra, processo, estado seguinte),
        # com os estados como tuplos na ordem de nomes(N)
        lista_nomes = nomes(N)
        pos = {}
        for k in range(len(lista_nomes)):
            pos[lista_nomes[k]] = k

        def muda(alteracoes):
            # cópia do estado com as variáveis de alteracoes trocadas; as outras ficam iguais
            novo = list(estado)
            for v in alteracoes:
                novo[pos[v]] = alteracoes[v]
            return tuple(novo)

        res = []
        for i in range(N):
            w = 'w' + str(i)
            c = 'c' + str(i)
            t = 't' + str(i)
            t_seg = 't' + str((i + 1) % N)
            inativo = not estado[pos[w]] and not estado[pos[c]]
            if inativo:
                res.append(('pedir', i, muda({w: True})))
            if estado[pos[w]] and estado[pos[t]]:
                res.append(('entrar', i, muda({w: False, c: True})))
            if estado[pos[c]]:
                res.append(('sair', i, muda({c: False, t: False, t_seg: True})))
            if inativo and estado[pos[t]]:
                res.append(('passar', i, muda({t: False, t_seg: True})))
            if regenera and estado[pos[w]] and not estado[pos[t]]:
                res.append(('regenerar', i, muda({t: True})))
        return res
    return descreve, ler_traco, para_tuplo, sucessores_py


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""**Referência independente (BFS).** `alcancaveis(N, regenera)` faz uma pesquisa em largura a partir do estado inicial usando só as regras escritas em Python (`sucessores_py`), sem z3. Dá os estados alcançáveis e a distância de cada um ao início, e é a referência contra a qual a secção **Validação** compara todos os algoritmos. A tabela mostra que a variante segura nunca chega ao erro e que a variante com regeneração chega.""")
    return


@app.cell
def _(sucessores_py):
    def estado_inicial(N):
        # tuplo na ordem de nomes(N): todos inativos, só o processo 0 com o testemunho
        valores = []
        for i in range(N):
            valores = valores + [False, False, i == 0]
        return tuple(valores)

    def e_erro(N, estado):
        # dois ou mais processos na secção crítica (c_i está na posição 3i + 1 do tuplo)
        dentro = 0
        for i in range(N):
            if estado[3 * i + 1]:
                dentro = dentro + 1
        return dentro >= 2

    def alcancaveis(N, regenera=False):
        # pesquisa em largura a partir do estado inicial, só com Python (sem z3):
        # devolve um dicionário estado -> distância ao estado inicial
        ini = estado_inicial(N)
        dist = {ini: 0}
        fila = [ini]
        k = 0
        while k < len(fila):
            atual = fila[k]
            k = k + 1
            for (regra, i, seg) in sucessores_py(N, atual, regenera):
                if seg not in dist:
                    dist[seg] = dist[atual] + 1
                    fila.append(seg)
        return dist

    def resumo_bfs(N, regenera=False):
        # uma linha da tabela: número de estados, se o erro é alcançável e a que distância
        dist = alcancaveis(N, regenera)
        ate_erro = None
        for e in dist:
            if e_erro(N, e) and (ate_erro is None or dist[e] < ate_erro):
                ate_erro = dist[e]
        return {'N': N, 'variante': nome_variante(regenera),
                'estados alcançáveis': len(dist),
                'profundidade máxima': max(dist.values()),
                'erro alcançável': ate_erro is not None,
                'transições até ao erro': ate_erro}
    return alcancaveis, e_erro, estado_inicial, resumo_bfs


@app.cell
def _(mo, resumo_bfs):
    _linhas = []
    for _reg in [False, True]:
        for _N in range(2, 7):
            _linhas.append(resumo_bfs(_N, _reg))
    mo.ui.table(_linhas, selection=None)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""Na alínea 1 foi usado o Claude (LLM). Conversa: https://claude.ai/share/a81dcbe7-9fac-44a1-abda-aa86e3b5b311""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 2 — a $k$-indução do TP2 falha para $k$ pequeno

    A propriedade é $P = \neg\mathsf{E}$. `k_inducao(S, k)` é o `kinduction_always` do TP2, com a mesma lógica, mas devolve um dicionário em vez de imprimir:

    - **caso base:** $\mathsf{I}(s_0) \land \mathsf{T}(s_0,s_1) \land \dots \land \mathsf{T}(s_{k-2},s_{k-1}) \land \bigvee_{i<k} \neg P(s_i)$; se for `sat`, a propriedade é **FALSA**;
    - **passo:** $\bigwedge_{i<k} \big(P(s_i) \land \mathsf{T}(s_i,s_{i+1})\big) \land \neg P(s_k)$; se for `sat`, o resultado é **INCONCLUSIVA** e o modelo dá o contraexemplo, os $k+1$ estados $s_0, \dots, s_k$;
    - se os dois forem `unsat`, a propriedade está **PROVADA**.

    Com `simples=True`, o passo exige também que os $k+1$ estados sejam todos diferentes (caminho simples, com o `diferentes` do TP2 alargado a todas as variáveis). O dicionário devolvido tem `'base'` e `'passo'` (`'ok'` ou `'falha'`), a `'conclusao'` e o `'contraexemplo'`: os estados do teste que falhou, com uma coluna `P` que diz se cada estado é seguro.
    """
    )
    return


@app.cell
def _(ler_traco, time, z3):
    def verifica(s):
        r = s.check()
        if r == z3.unknown:
            raise RuntimeError('o Z3 respondeu unknown: ' + s.reason_unknown())
        return r

    def diferentes(S, s1, s2):
        # os dois estados diferem em pelo menos uma variável
        conds = []
        for v in S['nomes']:
            conds.append(s1[v] != s2[v])
        return z3.Or(conds)

    def seguro(S,s):
        return z3.Not(S['error'](s))

    def k_inducao(S, k, prop=None, simples=False):
        if k < 1:
            raise ValueError('o valor de k tem de ser superior ou igual a 1')

        if prop is None:
            def prop(s):                  # P = ¬E, só com o estado como argumento
                return seguro(S, s)

        traco = []
        for i in range(k + 1):
            traco.append(S['declare'](i))

        res = {'k': k,'base': None,'passo': None,'conclusao': None,'contraexemplo': None,'modelo': None,'estados': None}

        # caso base: k estados a partir de I, algum deles a violar prop
        s = z3.Solver()
        s.add(S['init'](traco[0]))
        for i in range(k - 1):
            s.add(S['trans'](traco[i], traco[i + 1]))
        falhas = []
        for i in range(k):
            falhas.append(z3.Not(prop(traco[i])))
        s.add(z3.Or(falhas))

        if verifica(s) == z3.sat:
            m = s.model()
            fim = k - 1
            for i in range(k):
                if z3.is_false(m.eval(prop(traco[i]), model_completion=True)):
                    fim = i
                    break
            res['base'] = 'falha'
            res['conclusao'] = 'FALSA'
            res['contraexemplo'] = ler_traco(m, traco[:fim + 1], prop)   # traco[:fim+1]: os estados 0..fim
            return res
        res['base'] = 'ok'

        # passo: k estados seguidos com prop e o seguinte sem prop
        s.reset()
        for i in range(k):
            s.add(prop(traco[i]))
            s.add(S['trans'](traco[i], traco[i + 1]))
        s.add(z3.Not(prop(traco[k])))

        if simples:
            for i in range(k + 1):
                for j in range(i + 1, k + 1):
                    s.add(diferentes(S, traco[i], traco[j]))

        if verifica(s) == z3.sat:
            m = s.model()
            res['passo'] = 'falha'
            res['conclusao'] = 'INCONCLUSIVA'
            res['contraexemplo'] = ler_traco(m, traco, prop)
            res['modelo'] = m
            res['estados'] = traco
            return res

        res['passo'] = 'ok'
        res['conclusao'] = 'PROVADA'
        return res

    def procura_k(S, K, simples=False):
        # corre k = 1, 2, ..., K e para no primeiro k que não dá INCONCLUSIVA
        linhas = []
        for k in range(1, K + 1):
            t0 = time.perf_counter() 
            r = k_inducao(S, k, simples=simples)
            linhas.append({'k': k, 'base': r['base'], 'passo': r['passo'], 'conclusao': r['conclusao'],'tempo (s)': round(time.perf_counter() - t0, 3)})
            if r['conclusao'] != 'INCONCLUSIVA':
                break
        return linhas
    return k_inducao, procura_k, seguro


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""**Resultado.**""")
    return


@app.cell
def _(anel, mo, procura_k):
    # k = 1, 2, ..., 10 para N = 2, 3, com e sem caminhos simples; resume onde parou
    _linhas = []
    for _N in [2, 3]:
        for _simples in [False, True]:
            _r = procura_k(anel(_N), 10, simples=_simples)
            _falha = []
            for _l in _r:
                if _l['conclusao'] == 'INCONCLUSIVA':
                    _falha.append(_l['k'])
            _tempo = 0
            for _l in _r:
                _tempo = _tempo + _l['tempo (s)']
            _linhas.append({'N': _N, 'caminhos simples': _simples,
                            'passo falha para k =': str(_falha[0]) + '..' + str(_falha[-1]) if _falha else '—',
                            'conclusão final': _r[-1]['conclusao'] + ' (k = ' + str(_r[-1]['k']) + ')',
                            'tempo total (s)': round(_tempo, 3)})
    mo.vstack([mo.md('`procura_k` com $k \\le 10$:'), mo.ui.table(_linhas, selection=None)])
    return


@app.cell
def _(mo):
    kc_N = mo.ui.slider(2, 4, value=3, label='N', show_value=True)
    kc_k = mo.ui.slider(1, 6, value=2, label='k', show_value=True)
    kc_simples = mo.ui.checkbox(value=True, label='só caminhos simples')
    mo.hstack([kc_N, kc_k, kc_simples], justify='start')
    return kc_N, kc_k, kc_simples


@app.cell
def _(
    alcancaveis,
    anel,
    descreve,
    explica,
    k_inducao,
    kc_N,
    kc_k,
    kc_simples,
    mo,
    para_tuplo,
):
    _S = anel(kc_N.value)
    _r = k_inducao(_S, kc_k.value, simples=kc_simples.value)
    if _r['passo'] != 'falha':
        _saida = mo.md('Com $N = ' + str(kc_N.value) + '$ e $k = ' + str(kc_k.value) + '$ a $k$-indução dá **'
                       + _r['conclusao'] + '**: não há contraexemplo ao passo.')
    else:
        _alc = alcancaveis(kc_N.value)                 # estados alcançáveis (BFS), para a última coluna
        _regras = ['—'] + descreve(_S, _r['contraexemplo'])
        _linhas = []
        for _i in range(len(_r['contraexemplo'])):
            _e = _r['contraexemplo'][_i]
            _l = {'estado': 's' + str(_i), 'regra': _regras[_i]}
            for _v in _S['nomes']:
                _l[_v] = int(_e[_v])                   # 1/0 em vez de True/False, para caber
            _l['P = ¬E'] = _e['P']
            _l['alcançável (BFS)'] = para_tuplo(_S, _e) in _alc
            _linhas.append(_l)
        _saida = mo.vstack([
            mo.md('Contraexemplo ao passo com $N = ' + str(kc_N.value) + '$ e $k = ' + str(kc_k.value)
                  + '$: os $k$ primeiros estados são seguros e o último não. Em $s_0$ falha: **'
                  + ', '.join(texto_falhas(explica(_S, _r))) + '**.'),
            mo.ui.table(_linhas, selection=None),
        ])
    _saida
    return


@app.function
def texto_falhas(falhas):
    """Texto para o explica: a lista de factos que falham, ou um aviso se a lista vier vazia."""
    if falhas:
        return falhas
    return ['nenhum dos dois factos (ver a coluna da BFS)']


@app.cell
def _(z3):
    def um_testemunho(S, s):
        # no máximo um testemunho: ¬(t_i ∧ t_j) para todos os i < j
        conds = []
        for i in range(S['N']):
            for j in range(i + 1, S['N']):
                conds.append(z3.Not(z3.And(s['t' + str(i)], s['t' + str(j)])))
        return z3.And(conds)

    def critica_com_testemunho(S, s):
        # quem está na secção crítica tem o testemunho: c_i → t_i para todo o i
        conds = []
        for i in range(S['N']):
            conds.append(z3.Implies(s['c' + str(i)], s['t' + str(i)]))
        return z3.And(conds)

    def inv_ref(S, s):
        return z3.And(um_testemunho(S, s), critica_com_testemunho(S, s))

    def explica(S, res):
        # que factos do protocolo falham no primeiro estado do contraexemplo do passo
        m = res['modelo']
        s0 = res['estados'][0]
        falhas = []
        if z3.is_false(m.eval(um_testemunho(S, s0), model_completion=True)):
            falhas.append('mais do que um testemunho')
        if z3.is_false(m.eval(critica_com_testemunho(S, s0), model_completion=True)):
            falhas.append('processo na secção crítica sem testemunho')
        return falhas
    return explica, inv_ref


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    **Porque é que o contraexemplo não é alcançável.** O argumento informal do enunciado ("há um só testemunho") apoia-se em dois factos que não estão escritos em nenhuma regra:

    1. há no máximo um testemunho: $\bigwedge_{i<j} \neg(t_i \land t_j)$;
    2. quem está na secção crítica tem o testemunho: $\bigwedge_i (c_i \to t_i)$, porque o **entrar** exige $t_i$ e não o tira.

    A sua conjunção, `inv_ref`, vale em todos os estados alcançáveis (tabela abaixo) e é incompatível com $\mathsf{E}$: se $c_i$ e $c_j$, então $t_i$ e $t_j$. O passo da $k$-indução não sabe nada disto: só sabe que os $k$ primeiros estados satisfazem $\neg\mathsf{E}$. O primeiro estado do contraexemplo viola um destes factos, por isso não é alcançável, e a partir dele chega-se ao erro.
    """
    )
    return


@app.cell
def _(
    alcancaveis,
    anel,
    e_invariante,
    explica,
    inv_ref,
    k_inducao,
    mo,
    nomes_para_valores,
    seguro,
    todos,
    z3,
):
    _linhas = []
    for _N in [2, 3, 4, 5]:
        _S = anel(_N)
        _inv = inv_ref(_S, _S['X'])
        # inv_ref avaliado (pelo z3) em cada estado alcançável da BFS
        _em_todos = True
        for _e in alcancaveis(_N):
            if not z3.is_true(z3.simplify(z3.substitute(_inv, nomes_para_valores(_S, _e)))):
                _em_todos = False
        # o primeiro estado do contraexemplo com k = 1 viola inv_ref?
        _r1 = k_inducao(_S, 1)
        # k-indução reforçada: P ∧ inv_ref em vez de P
        def _reforcada(s, _S=_S):
            return z3.And(seguro(_S, s), inv_ref(_S, s))
        _rr = k_inducao(_S, 1, prop=_reforcada)
        _linhas.append({'N': _N,
                        'estados alcançáveis': len(alcancaveis(_N)),
                        'inv_ref em todos': _em_todos,
                        'inv_ref passa e_invariante': todos(e_invariante(_S, _inv)),
                        'k = 1: s0 viola': ', '.join(explica(_S, _r1)),
                        'k-indução (k = 1) com P ∧ inv_ref': _rr['conclusao']})
    mo.ui.table(_linhas, selection=None)
    return


@app.cell
def _(z3):
    def nomes_para_valores(S, estado):
        # pares (variável de S['X'], BoolVal) para o z3.substitute, a partir de um tuplo da BFS
        pares = []
        for k in range(len(S['nomes'])):
            pares.append((S['X'][S['nomes'][k]], z3.BoolVal(estado[k])))
        return pares
    return (nomes_para_valores,)


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    **Porque é que aumentar $k$ não chega.** Sem caminhos simples e com $N \ge 3$, o passo falha para todo o $k$: com dois testemunhos há um ciclo de estados seguros (com os testemunhos em P0 e P1 e todos inativos, P1 passa a P2, P0 passa a P1 e P2 passa a P0, e volta-se ao início), e o passo pode dar as voltas que quiser ao ciclo antes de P0 e P1 pedirem e entrarem. Com $N = 2$ o ciclo não existe, porque o primeiro passar junta os dois testemunhos num só. Com caminhos simples, a $k$-indução acaba por provar, porque o espaço de estados é finito; mas só quando $k$ passa o comprimento do maior caminho simples de estados seguros (inalcançáveis) que acaba no erro, e esse comprimento cresce depressa com $N$.

    Na alínea 2 foi usado o Claude (LLM). Conversa: https://claude.ai/share/36503bd4-e356-4328-94d9-ac33ee882491
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 3 — PDR com o `pdr_lia.py`

    O `PDR` do `pdr_lia.py` resolve CHC's lineares sobre um CFA com variáveis inteiras. As três células seguintes são cópias desse ficheiro, sem mudanças. Só é preciso traduzir o SFOTS para esse formato.

    **Tradução (`cfa_anel`).** Cada booleano $b$ passa a um inteiro $b \in \{0, 1\}$, e "$b$ verdadeiro" passa a $b = 1$ (a função interna `para_int` faz isto com `z3.substitute`). O CFA tem três locais, `system → do → error`, e `do` é o único local de trabalho:

    | ramo | $\tau$ |
    |---|---|
    | `(system, do)` | $\mathsf{I}(\mathsf{X}') \land \mathrm{dom}(\mathsf{X}')$ |
    | `(do, do)` | $\mathrm{dom}(\mathsf{X}) \land \mathsf{T}(\mathsf{X},\mathsf{X}') \land \mathrm{dom}(\mathsf{X}')$ |
    | `(do, error)` | $\mathrm{dom}(\mathsf{X}) \land \mathsf{E}(\mathsf{X}) \land \mathsf{X}' = \mathsf{X} \land \mathrm{dom}(\mathsf{X}')$ |

    com $\mathrm{dom}(\mathsf{Y}) \equiv \bigwedge_{y \in \mathsf{Y}} 0 \le y \le 1$. Um modelo das CHC's dá a $P_{\mathsf{do}}$ uma fórmula que contém os estados iniciais, é preservada pela transição e exclui o erro, isto é, um invariante indutivo do SFOTS. A falta de modelo dá um caminho até `error`.

    **Porquê o domínio.** Como $\neg b$ passa a $b \neq 1$, sem o domínio um inteiro como $b = 2$ também contaria como "falso", e o PDR teria de lidar com estados que não existem no SFOTS. Por isso o domínio está em $\mathsf{X}'$ em todos os ramos, como pedem as notas. Pô-lo também em $\mathsf{X}$ nos ramos que saem de `do` não muda os estados alcançáveis, e faz com que os modelos que o PDR obtém deem valores 0/1 a $\mathsf{X}$: com `usar_mbp=False`, cada predecessor é um estado concreto do SFOTS e, como só há $2^{3N}$ estados, o PDR termina.

    **De volta a `Bool`.** `para_bool` troca cada `Int(v)` por `If(v, 1, 0)` e simplifica: $P_{\mathsf{do}}$ passa a uma fórmula sobre `S['X']`, pronta para o `e_invariante`. Nas tabelas, "frames" é o `pdr.N` do professor; o nosso $N$ é o número de processos.
    """
    )
    return


@app.cell
def _(z3):
    # cópia do pdr_lia.py do professor, sem nenhuma mudança
    def mbp(model, elim, fml):
        """Model-based projection: elimina as variáveis `elim` de `fml`, guiado por `model`.
        O resultado R satisfaz  model ⊨ R  e  R → ∃ elim · fml."""
        n = len(elim)
        arr = (z3.z3types.Ast * n)(*[v.as_ast() for v in elim])
        r = z3.Z3_qe_model_project(fml.ctx_ref(), model.model, n, arr, fml.as_ast())
        return z3.ExprRef(r, fml.ctx)

    def literais(f):
        """Fórmula (conjunção) -> lista de literais; igualdades inteiras partidas em ≤ e ≥."""
        f = z3.simplify(f)
        if z3.is_true(f):
            return []
        if z3.is_and(f):
            return [l for c in f.children() for l in literais(c)]
        if z3.is_eq(f) and z3.is_int(f.arg(0)):
            return [f.arg(0) <= f.arg(1), f.arg(0) >= f.arg(1)]
        return [f]

    def conj(cubo):
        return z3.And(cubo) if len(cubo) > 1 else (cubo[0] if cubo else z3.BoolVal(True))
    return conj, literais, mbp


@app.cell
def _(z3):
    # cópia do pdr_lia.py do professor, sem nenhuma mudança (sem a função exemplos, que aqui não se usa)
    class CFA:
        """Variáveis inteiras, local inicial, local de erro e uma relação τ(X,X') por ramo."""

        def __init__(self, nomes, ramos, programa, init="system", error="error"):
            self.nomes = nomes
            self.X = [z3.Int(n) for n in nomes]
            self.Xp = [z3.Int(n + "'") for n in nomes]
            self.init, self.error = init, error
            self.ramos = ramos
            self.programa = programa
            self.locais = sorted({l for e in ramos for l in e},
                                 key=lambda l: (l != init, l == error))

        def linha(self, f):                 # f(X) -> f(X')
            return z3.substitute(f, *zip(self.X, self.Xp))

        def entradas(self, l):              # ramos que chegam a l
            return [(a, t) for (a, b), t in self.ramos.items() if b == l]
    return (CFA,)


@app.cell
def _(conj, literais, mbp, z3):
    # cópia do pdr_lia.py do professor, sem nenhuma mudança
    class Limite(Exception):
        pass

    class PDR:
        def __init__(self, S, generalizar=True, usar_mbp=True, max_N=10, max_passos=300):
            self.S, self.generalizar, self.usar_mbp = S, generalizar, usar_mbp
            self.max_N, self.max_passos = max_N, max_passos
            self.lemas = {l: [] for l in S.locais}    # local -> [[cubo, nível]] ; lema = ¬cubo
            self.N, self.passos, self.log = 0, 0, []

        def nota(self, acao, local, formula):
            self.log.append({"N": self.N, "ação": acao, "local": local, "fórmula": formula})

        def F(self, i, l):
            """Frame F_i(ℓ): conjunção dos lemas de nível ≥ i."""
            if l == self.S.init:
                return z3.BoolVal(True)
            if i == 0:
                return z3.BoolVal(False)
            return z3.And([z3.Not(conj(c)) for c, k in self.lemas[l] if k >= i])

        def tem_predecessor(self, cubo, l, i):
            """Algum ramo (a,l) com F_{i-1}(a) ∧ τ ∧ cubo' satisfazível?"""
            for a, tau in self.S.entradas(l):
                s = z3.Solver()
                s.add(self.F(i - 1, a), tau, self.S.linha(conj(cubo)))
                if s.check() == z3.sat:
                    return a, tau, s.model()
            return None

        def predecessor(self, tau, cubo, m):
            S = self.S
            if self.usar_mbp:      # cubo de (des)igualdades lineares: cobre infinitos estados
                return literais(mbp(m, S.Xp, z3.And(tau, S.linha(conj(cubo)))))
            return [v == m.eval(v, model_completion=True) for v in S.X]   # um só estado

        def generaliza(self, cubo, l, i):
            """Retira literais enquanto o cubo continuar sem predecessores em F_{i-1}."""
            if not self.generalizar:
                return cubo
            cubo = list(cubo)
            for lit in list(cubo):
                menor = [k for k in cubo if not k.eq(lit)]
                if self.tem_predecessor(menor, l, i) is None:
                    cubo = menor
            return cubo

        def novo_lema(self, cubo, l, nivel):
            for lem in self.lemas[l]:
                if len(lem[0]) == len(cubo) and all(a.eq(b) for a, b in zip(lem[0], cubo)):
                    lem[1] = max(lem[1], nivel)
                    return
            self.lemas[l].append([cubo, nivel])

        def bloqueia(self, cubo, l, i):
            """Trata a obrigação (cubo, l, i). Devolve None ou o caminho de um contra-exemplo."""
            S = self.S
            pilha = [(cubo, l, i, None)]
            while pilha:
                self.passos += 1
                if self.passos > self.max_passos:
                    raise Limite
                ob = pilha[-1]
                cubo, l, i, _ = ob
                if l == S.init:                       # P_system = True: é um estado inicial
                    caminho = []
                    while ob:
                        caminho.append(ob[1])
                        ob = ob[3]
                    self.nota("contra-exemplo", "", " → ".join(caminho))
                    return caminho
                r = self.tem_predecessor(cubo, l, i)
                if r is None:
                    g = self.generaliza(cubo, l, i)
                    j = i                             # empurra o lema o mais longe possível
                    while j < self.N and self.tem_predecessor(g, l, j + 1) is None:
                        j += 1
                    self.novo_lema(g, l, j)
                    self.nota(f"lema em F_{j}", l, str(z3.simplify(z3.Not(conj(g)))))
                    pilha.pop()
                else:
                    a, tau, m = r
                    p = self.predecessor(tau, cubo, m)
                    self.nota(f"obrigação de nível {i - 1}", a, str(conj(p)))
                    pilha.append((p, a, i - 1, ob))
            return None

        def propaga(self):
            """Empurra lemas; devolve i se F_i = F_{i+1} em todos os locais."""
            for i in range(1, self.N + 1):
                for l in self.S.locais:
                    for lem in self.lemas[l]:
                        if lem[1] == i and self.tem_predecessor(lem[0], l, i + 1) is None:
                            lem[1] = i + 1
                if all(k != i for l in self.S.locais for _, k in self.lemas[l]):
                    return i
            return None

        def resolve(self):
            S = self.S
            try:
                while self.N < self.max_N:
                    self.N += 1
                    self.nota("novo frame", "", f"N = {self.N}")
                    cex = self.bloqueia([], S.error, self.N)
                    if cex:
                        return "unsat", cex
                    i = self.propaga()
                    if i is not None:
                        self.nota("ponto fixo", "", f"F_{i} = F_{i + 1}")
                        return "sat", {l: z3.simplify(self.F(i + 1, l)) for l in S.locais}
            except Limite:
                self.nota("limite de passos", "", f"{self.max_passos} obrigações tratadas")
            return "unknown", None
    return (PDR,)


@app.cell
def _(CFA, z3):
    def cfa_anel(S):
        """Tradução do SFOTS (Bool) para o CFA do pdr_lia.py (Int em {0, 1}), com os três ramos da tabela."""
        # as variáveis inteiras com os mesmos nomes que o CFA do professor vai criar: Int('w0') e Int("w0'")
        X_int = {}
        Xp_int = {}
        for v in S['nomes']:
            X_int[v] = z3.Int(v)
            Xp_int[v] = z3.Int(v + "'")

        def para_int(f):
            # cada Bool b (em X ou em X') passa a b == 1
            pares = []
            for v in S['nomes']:
                pares.append((S['X'][v], X_int[v] == 1))
                pares.append((S['Xp'][v], Xp_int[v] == 1))
            return z3.substitute(f, pares)

        def dom(Y):
            # 0 <= y <= 1 para todas as variáveis de Y
            conds = []
            for v in S['nomes']:
                conds.append(0 <= Y[v])
                conds.append(Y[v] <= 1)
            return z3.And(conds)

        def iguais(Y, Z):
            # Z = Y, variável a variável
            conds = []
            for v in S['nomes']:
                conds.append(Z[v] == Y[v])
            return z3.And(conds)

        ramos = {}
        ramos[('system', 'do')] = z3.And(para_int(S['init'](S['Xp'])), dom(Xp_int))
        ramos[('do', 'do')] = z3.And(dom(X_int), para_int(S['T']), dom(Xp_int))
        ramos[('do', 'error')] = z3.And(dom(X_int), para_int(S['E']), iguais(X_int, Xp_int), dom(Xp_int))
        texto = 'anel com ' + str(S['N']) + ' processos'
        if S['regenera']:
            texto = texto + ', com regeneração'
        return CFA(S['nomes'], ramos, texto)


    def para_bool(S, f):
        # cada Int(v) passa a If(v, 1, 0), com v o Bool de S['X']; o simplify limpa os If
        pares = []
        for v in S['nomes']:
            pares.append((z3.Int(v), z3.If(S['X'][v], 1, 0)))
        return z3.simplify(z3.substitute(f, pares), push_ite_arith=True)
    return cfa_anel, para_bool


@app.cell
def _(z3):
    # medidas dos invariantes, usadas aqui e na alínea 5
    def lista_lemas(f):
        """Os lemas (ou cláusulas) de um invariante: os filhos do And de topo, ou a própria fórmula."""
        if z3.is_and(f):
            return f.children()
        return [f]


    def conta_disjuntos(f):
        """Número de disjuntos de um Or, entrando também nos Or encaixados."""
        if z3.is_or(f):
            total = 0
            for ch in f.children():
                total = total + conta_disjuntos(ch)
            return total
        return 1


    def partes(f):
        """Dimensão do invariante: disjuntos (Or de topo, no itp_mc) ou lemas (And de topo, no PDR e no Spacer)."""
        if z3.is_or(f):
            return conta_disjuntos(f)
        return len(lista_lemas(f))


    def tamanho(f):
        """Número de nós da fórmula (cada nó conta 1, mais os nós dos filhos)."""
        total = 1
        for ch in f.children():
            total = total + tamanho(ch)
        return total


    def bonito(f):
        """Escreve uma fórmula booleana do z3 com ¬, ∧, ∨ e →, para as tabelas."""
        if z3.is_true(f):
            return '⊤'
        if z3.is_false(f):
            return '⊥'
        if z3.is_not(f):
            if z3.is_const(f.arg(0)):
                return '¬' + str(f.arg(0))
            return '¬(' + bonito(f.arg(0)) + ')'
        if z3.is_and(f):
            sep = ' ∧ '
        elif z3.is_or(f):
            sep = ' ∨ '
        elif z3.is_implies(f):
            sep = ' → '
        else:
            return str(f)
        textos = []
        for ch in f.children():
            t = bonito(ch)
            if z3.is_and(ch) or z3.is_or(ch) or z3.is_implies(ch):
                t = '(' + t + ')'
            textos.append(t)
        return sep.join(textos)
    return bonito, lista_lemas, partes, tamanho


@app.cell
def _(PDR, anel, cfa_anel, mo, para_bool, partes, tamanho, time):
    pdr_inv = {}                                       # N -> invariante do PDR já em Bool (usado mais abaixo)
    _linhas = []
    for _N in [2, 3]:
        _S = anel(_N)
        _t0 = time.perf_counter()
        _pdr = PDR(cfa_anel(_S), usar_mbp=False, max_N=40, max_passos=100000)
        _res, _w = _pdr.resolve()
        _l = {'N': _N, 'resultado': _res, 'frames': _pdr.N, 'obrigações': _pdr.passos,
              'lemas': None, 'nós': None, 'tempo (s)': round(time.perf_counter() - _t0, 3)}
        if _res == 'sat':                              # _w é o invariante por local
            pdr_inv[_N] = para_bool(_S, _w['do'])
            _l['lemas'] = partes(pdr_inv[_N])
            _l['nós'] = tamanho(pdr_inv[_N])
        _linhas.append(_l)
    mo.vstack([mo.md('PDR na variante segura (`sat` = há invariante):'), mo.ui.table(_linhas, selection=None)])
    return (pdr_inv,)


@app.cell
def _(bonito, lista_lemas, mo, pdr_inv):
    mo.stop(2 not in pdr_inv, mo.md('_O PDR não devolveu invariante com $N = 2$._'))
    _linhas = []
    _lemas = lista_lemas(pdr_inv[2])
    for _i in range(len(_lemas)):
        _linhas.append({'lema': _i + 1, 'fórmula': bonito(_lemas[_i])})
    mo.vstack([mo.md('Lemas de $P_{\\mathsf{do}}$ com $N = 2$, já em `Bool`:'), mo.ui.table(_linhas, selection=None)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""**Leitura do invariante.** Cada lema exclui um cubo de estados. Com $N = 2$ aparecem as duas metades do argumento informal, $\neg(t_0 \land t_1)$ (no máximo um testemunho) e $c_1 \to t_1$, e lemas que excluem o erro ($\neg(c_0 \land c_1)$) ou estados a partir dos quais se chega a ele ($\neg(c_0 \land t_1)$: P1 entraria). O PDR não precisa de $c_0 \to t_0$ inteiro: chega-lhe excluir os estados com $c_0$ a partir dos quais o erro é alcançável. A verificação no SFOTS `Bool` faz-se com o `e_invariante`, mais abaixo.""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 3 — interpolantes e invariantes (ficha 9), com interpolantes via CHC's

    **Algoritmo** (1.ª parte do Capítulo 4). Seja $\mathsf{R}_n \equiv \mathsf{I} \land \mathsf{T}^n$ (estados $X_0, \dots, X_n$ a partir de $\mathsf{I}$) e $\mathsf{U}_m \equiv \mathsf{E} \land \mathsf{B}^m$ (estados $Y_0, \dots, Y_m$ para trás a partir de $\mathsf{E}$, com $\mathsf{B}$ a transição inversa). Para cada par $(n, m)$:

    1. se $\mathsf{R}_n \land (X_n = Y_m) \land \mathsf{U}_m$ é satisfazível, há um caminho do início ao erro: **unsafe**;
    2. senão, $C$ é o interpolante de $(\mathsf{R}_n \land X_n = Y_m,\ \mathsf{U}_m)$, que só fala de $Y_m$: contém os estados a que se chega em $n$ passos e exclui os que chegam ao erro em $m$;
    3. se $C$ é invariante ($C \land \mathsf{T} \land \neg C'$ insatisfazível): **safe**;
    4. senão, `find_maj` procura um majorante $S \supseteq C$ invariante e disjunto de $\mathsf{U}_m$. Começa com $S = C$: se a imagem de $S$ toca em $\mathsf{U}_m$, falha; senão calcula o interpolante da imagem com $\mathsf{U}_m$ e, se ele já está contido em $S$, $S$ é invariante (**safe**); se não está, junta-o a $S$ com um `Or` e repete;
    5. se o `find_maj` falhar, aumenta-se $n$ ou $m$ e volta-se a 1.

    **Estratégia e limites.** $n$ e $m$ crescem alternadamente, como no `imc` da ficha 9: $(0,0), (1,0), (1,1), (2,1), \dots$. No máximo 60 pares, 30 voltas do `find_maj` por par e, opcionalmente, um limite de tempo.

    **Espera.** Dentro do algoritmo usa-se $\mathsf{T} \lor (\mathsf{X}' = \mathsf{X})$. Assim $\mathsf{R}_n$ e $\mathsf{U}_m$ passam a "em até $n$ passos" e "em até $m$ passos", o que dá $\mathsf{I} \subseteq \mathsf{R}_n$ e $\mathsf{E} \subseteq \mathsf{U}_m$: o $S$ final contém $\mathsf{I}$, é indutivo e exclui $\mathsf{E}$. Os estados alcançáveis são os mesmos, e um invariante de $\mathsf{T} \lor (\mathsf{X}' = \mathsf{X})$ é também invariante de $\mathsf{T}$. Sem espera (a ficha 9 à letra), $S$ só exclui os estados que chegam ao erro em *exatamente* $m$ passos e pode conter estados de erro, como se vê na verificação.

    **Interpolantes via CHC's.** O `interpolate` do `chclauses.py` põe ao Spacer as CHC's $\forall a, c \cdot A \to Itp(c)$ e $\forall b, c \cdot Itp(c) \land B \to \mathtt{False}$, e o modelo de $Itp$ é o interpolante. As três células seguintes são cópias com estas mudanças:

    | função | mudança | porquê |
    |---|---|---|
    | `free_arith_vars` | apanha constantes `Int` **e** `Bool` | o SFOTS é proposicional: sem isto não há variáveis e o `ForAll` falha |
    | `solve_horn` | sem o `s.proof()` no caso `unsat` | exigia `z3.set_param(proof=True)`, que abranda todos os solvers; só se pedem interpolantes de pares insatisfazíveis |
    | `interpolate` | `shared` ordenado; sem `ForAll` quando não há variáveis; resultado simplificado; `unknown` levanta `RuntimeError` | a mesma ordem de argumentos de `Itp`; o z3 recusa `ForAll` sem variáveis; interpolantes mais curtos; um `unknown` não pode passar por "não há interpolante" |

    O modelo avalia-se com `ans.eval(Itp(*shared))`, **sem** `model_completion`: com essa opção, o z3 dava valores às próprias variáveis partilhadas e o interpolante ficava reduzido a `True` ou `False`. Se um interpolante vier com quantificadores, o `interpolant` elimina-os com `z3.Tactic('qe')` (o domínio é finito) e conta-os.

    **Da ficha 9.** O código foi passado de pySMT para z3, com os mesmos nomes, e corrigido onde estava errado: o `forward` e o `backward` usam etiquetas diferentes (`'r'` e `'s'`) para as variáveis não colidirem, o `find_maj` falha quando a imagem toca em $\mathsf{U}_m$ e testa a inclusão do novo interpolante em $S$ (depois de o passar ao estado corrente), e o `imc` interpola o par $(\mathsf{R}_n \land X_n = Y_m,\ \mathsf{U}_m)$.
    """
    )
    return


@app.cell
def _(z3):
    # cópia do solve_horn do chclauses.py, sem o s.proof() no caso unsat
    def solve_horn(chc, pp=False, q3=False, max_unfold=10, verbosity=0):
        z3.set_param(verbose=verbosity)

        s = z3.SolverFor('HORN')
        s.set('engine', 'spacer')
        s.set('spacer.order_children', 2)
        if not pp:
            s.set('xform.inline_eager', False)
            s.set('xform.inline_linear', False)
            s.set('xform.slice', False)

        if max_unfold > 0:
            s.set('spacer.max_level', max_unfold)

        if q3:
            # allow quantified variables in pobs
            s.set('spacer.ground_pobs', False)
            # enable quantified generalization
            s.set('spacer.q3.use_qgen', True)

        # add constraints to solver
        s.add(chc)
        if verbosity > 0:
            print(s.sexpr())
        # run solver
        res = s.check()
        # extract model
        answer = None
        if res == z3.sat:
            answer = s.model()
        return res, answer
    return (solve_horn,)


@app.cell
def _(z3):
    # cópia do free_arith_vars do chclauses.py, que passa a apanhar também constantes Bool
    def free_arith_vars(fml):
        seen = set([])
        vars = set([])

        int_sort = z3.IntSort()
        bool_sort = z3.BoolSort()

        def fv(seen,vars,f):
            if f in seen:
                return
            seen |= {f}
            if (f.sort().eq(int_sort) or f.sort().eq(bool_sort)) and z3.is_const(f) and f.decl().kind() == z3.Z3_OP_UNINTERPRETED:
                vars |= {f}
            for ch in f.children():
                fv(seen,vars,ch)
        fv(seen,vars,fml)
        return vars
    return (free_arith_vars,)


@app.cell
def _(free_arith_vars, solve_horn, z3):
    # cópia do interpolate do chclauses.py, com as mudanças da tabela
    def interpolate(A,B):

        As = free_arith_vars(A)
        Bs = free_arith_vars(B)

        shared = sorted(As & Bs, key=lambda s: s.get_id())

        Itp = z3.Function('Itp', *[s.sort() for s in shared] + [z3.BoolSort()])
        def forall(vs, f):
            vs = list(vs)
            return z3.ForAll(vs, f) if vs else f

        left = forall(As, z3.Implies(A,Itp(*shared)))
        right = forall(Bs, z3.Implies(Itp(*shared),z3.Not(B)))

        res,ans = solve_horn([left,right])
        if res == z3.sat:
            # sem model_completion: as variáveis partilhadas têm de ficar livres no interpolante
            return z3.simplify(ans.eval(Itp(*shared)))
        if res == z3.unknown:
            raise RuntimeError("interpolate: Spacer devolveu unknown")
        return None   # A ∧ B satisfazível: não há interpolante
    return (interpolate,)


@app.cell
def _(free_arith_vars, interpolate, z3):
    # --- funções auxiliares da ficha 9, passadas de pySMT para z3 ---

    def genState(vars, s, i):
        # cópia i das variáveis com a etiqueta s: 'w0!r3', 'c0!r3', ...
        state = {}
        for v in vars:
            state[v] = z3.Bool(v + '!' + s + str(i))
        return state


    def baseName(s):
        # nome base de uma variável: 'w0!r3' -> 'w0' (a parte antes do '!')
        return s.split('!')[0]


    def rename(form, state):
        # troca cada variável livre de form pela variável com o mesmo nome base em state
        pares = []
        for x in free_arith_vars(form):
            pares.append((x, state[baseName(x.decl().name())]))
        return z3.substitute(form, pares)


    def same(state1, state2):
        # os dois estados são iguais
        conds = []
        for x in state1:
            conds.append(state1[x] == state2[x])
        return z3.And(conds)


    def invert(trans):
        # transição inversa: b(u, v) = trans(v, u)
        def b(u, v):
            return trans(v, u)
        return b


    def is_sat(f):
        s = z3.Solver()
        s.add(f)
        r = s.check()
        if r == z3.unknown:
            raise RuntimeError('o Z3 respondeu unknown: ' + s.reason_unknown())
        return r == z3.sat


    def is_unsat(f):
        return not is_sat(f)


    def is_valid(f):
        return is_unsat(z3.Not(f))


    def tem_quantificador(f):
        if z3.is_quantifier(f):
            return True
        for ch in f.children():
            if tem_quantificador(ch):
                return True
        return False


    def interpolant(A, B, cont):
        # interpolate + contagem; se o interpolante tiver quantificadores, elimina-os com qe
        C = interpolate(A, B)
        cont['interpolantes'] = cont['interpolantes'] + 1
        if C is not None and tem_quantificador(C):
            cont['com quantificadores'] = cont['com quantificadores'] + 1
            C = z3.simplify(z3.Tactic('qe')(C).as_expr())
        return C
    return (
        genState,
        interpolant,
        invert,
        is_sat,
        is_unsat,
        is_valid,
        rename,
        same,
    )


@app.cell
def _(genState, interpolant, is_sat, is_unsat, is_valid, rename, z3):
    # --- o algoritmo da ficha 9 (forward, backward, is_invariant, find_maj, contraex), corrigido ---

    def forward(vars, init, trans, n):
        # R_n = I(X_0) ∧ T(X_0, X_1) ∧ ... ∧ T(X_{n-1}, X_n); devolve a fórmula e os estados
        steps = []
        for k in range(n + 1):
            steps.append(genState(vars, 'r', k))
        conds = [init(steps[0])]
        for k in range(n):
            conds.append(trans(steps[k], steps[k + 1]))
        return z3.And(conds), steps


    def backward(vars, error, back, m):
        # U_m = E(Y_0) ∧ B(Y_0, Y_1) ∧ ... ∧ B(Y_{m-1}, Y_m), com B a transição inversa
        steps = []
        for k in range(m + 1):
            steps.append(genState(vars, 's', k))
        conds = [error(steps[0])]
        for k in range(m):
            conds.append(back(steps[k], steps[k + 1]))
        return z3.And(conds), steps


    def is_invariant(vars, trans, C):
        # C ∧ T ∧ ¬C' é insatisfazível
        cur = genState(vars, 'c', 0)
        nxt = genState(vars, 'n', 0)
        return is_unsat(z3.And(rename(C, cur), trans(cur, nxt), z3.Not(rename(C, nxt))))


    def find_maj(vars, trans, error, back, C, m, max_maj, cont):
        # procura um majorante maj ⊇ C invariante e disjunto de U_m (o S da ficha 9); None se falhar
        curr = genState(vars, 'c', 0)
        prev = genState(vars, 'p', 0)
        U, us = backward(vars, error, back, m)
        y = us[-1]                                    # us[-1] é o último elemento: Y_m
        maj = C
        for volta in range(max_maj):
            cont['voltas find_maj'] = cont['voltas find_maj'] + 1
            A = z3.And(rename(maj, prev), trans(prev, y))   # a imagem de maj, em Y_m
            if is_sat(z3.And(A, U)):
                return None                           # a imagem toca em U_m: falha
            new = interpolant(A, U, cont)
            if new is None:
                return None
            new = rename(new, curr)                   # de Y_m para o estado corrente
            if is_valid(z3.Implies(new, maj)):
                return maj                            # a imagem já está dentro de maj: é invariante
            maj = z3.Or(maj, new)
        return None


    def contraex(V, rs, us):
        # caminho do início ao erro: X_0, ..., X_n (= Y_m), Y_{m-1}, ..., Y_0
        s = z3.Solver()
        s.add(V)
        assert s.check() == z3.sat
        model = s.model()
        path = []
        for st in rs:
            path.append(st)
        for k in range(len(us) - 2, -1, -1):          # k = m-1, m-2, ..., 0 (range com passo -1)
            path.append(us[k])
        traco = []
        for st in path:
            e = {}
            for v in st:
                e[v] = z3.is_true(model.eval(st[v], model_completion=True))
            if len(traco) == 0 or traco[-1] != e:     # com espera pode haver estados repetidos: tiram-se
                traco.append(e)
        return traco
    return backward, contraex, find_maj, forward, is_invariant


@app.cell
def _(
    backward,
    contraex,
    find_maj,
    forward,
    genState,
    interpolant,
    invert,
    is_invariant,
    is_sat,
    rename,
    same,
    time,
    z3,
):
    def itp_mc(S, espera=True, max_iter=60, max_maj=30, limite=None):
        # o imc da ficha 9. Devolve (resultado, (n, m), x, contadores), com resultado 'safe' (x = invariante
        # sobre S['X']), 'unsafe' (x = traço de erro) ou 'unknown' (x = None)
        vars = S['nomes']
        init = S['init']
        error = S['error']

        def trans_espera(s, p):
            return z3.Or(S['trans'](s, p), same(s, p))

        if espera:
            trans = trans_espera
        else:
            trans = S['trans']
        back = invert(trans)
        curr = genState(vars, 'c', 0)

        cont = {'iterações': 0, 'voltas find_maj': 0, 'interpolantes': 0, 'com quantificadores': 0}
        inicio = time.perf_counter()
        n = 0
        m = 0
        for i in range(max_iter):
            if limite is not None and time.perf_counter() - inicio > limite:
                break
            cont['iterações'] = cont['iterações'] + 1
            R, rs = forward(vars, init, trans, n)
            U, us = backward(vars, error, back, m)
            x = rs[-1]
            y = us[-1]

            V = z3.And(R, same(x, y), U)
            if is_sat(V):
                return 'unsafe', (n, m), contraex(V, rs, us), cont

            C = interpolant(z3.And(R, same(x, y)), U, cont)    # fala só de Y_m
            C = rename(C, curr)
            if is_invariant(vars, trans, C):
                return 'safe', (n, m), rename(C, S['X']), cont

            maj = find_maj(vars, trans, error, back, C, m, max_maj, cont)
            if maj is not None:
                return 'safe', (n, m), rename(maj, S['X']), cont

            if i % 2 == 0:
                n = n + 1
            else:
                m = m + 1
        return 'unknown', (n, m), None, cont
    return (itp_mc,)


@app.cell
def _(anel, itp_mc, mo, partes, tamanho, time, z3):
    itp_res = {}                                       # (N, espera) -> (resultado, (n, m), invariante ou traço, contadores)
    _linhas = []
    for _N in [2, 3]:
        for _esp in [True, False]:
            _t0 = time.perf_counter()
            _res, _nm, _x, _cont = itp_mc(anel(_N), espera=_esp)
            _t = time.perf_counter() - _t0
            if _res == 'safe':
                _x = z3.simplify(_x)
            itp_res[(_N, _esp)] = (_res, _nm, _x, _cont)
            _l = {'N': _N, 'espera': _esp, 'resultado': _res, '(n, m)': str(_nm)}
            _l.update(_cont)
            _l['disjuntos'] = None
            _l['nós'] = None
            if _res == 'safe':
                _l['disjuntos'] = partes(_x)
                _l['nós'] = tamanho(_x)
            _l['tempo (s)'] = round(_t, 3)
            _linhas.append(_l)
    mo.vstack([mo.md('`itp_mc` na variante segura, com e sem espera:'), mo.ui.table(_linhas, selection=None)])
    return (itp_res,)


@app.cell
def _(bonito, itp_res, lista_lemas, mo, z3):
    _res, _nm, _inv, _ = itp_res[(2, True)]
    mo.stop(_res != 'safe', mo.md('_O `itp_mc` não deu safe com $N = 2$._'))
    _disj = [_inv]
    if z3.is_or(_inv):
        _disj = _inv.children()
    _linhas = []
    for _i in range(len(_disj)):
        _linhas.append({'disjunto': _i + 1, 'cláusulas': len(lista_lemas(_disj[_i])), 'fórmula': bonito(_disj[_i])})
    mo.vstack([mo.md('O $S$ final com $N = 2$ e espera, $(n, m) = ' + str(_nm) + '$, um disjunto por linha:'),
               mo.ui.table(_linhas, selection=None)])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""**Leitura.** Nenhum interpolante veio com quantificadores (coluna `com quantificadores`), por isso o `qe` não chegou a ser preciso. O $S$ final é uma disjunção: o primeiro interpolante $C$ mais os que o `find_maj` lhe juntou. Cada disjunto é uma conjunção de cláusulas curtas como $\neg t_0 \lor \neg t_1$ ou $\neg c_0 \lor \neg t_1$, os mesmos factos que aparecem nos lemas do PDR; mas $S$ repete-os em cada disjunto e por isso cresce depressa com $N$ (alínea 5). O par $(n, m)$ e o tamanho de $S$ podem mudar de corrida para corrida, porque dependem dos interpolantes que o Spacer escolhe.""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 3 — verificação independente dos invariantes

    `e_invariante(S, inv)` não usa nenhum dos algoritmos: faz três perguntas ao z3 e `inv` passa se as três derem `unsat`.

    | teste | fórmula insatisfazível | quer dizer |
    |---|---|---|
    | `I → inv` | $\mathsf{I} \land \neg\mathsf{inv}$ | `inv` contém os estados iniciais |
    | `indutivo` | $\mathsf{inv} \land \mathsf{T} \land \neg\mathsf{inv}'$ | `inv` é preservado por todas as transições |
    | `exclui E` | $\mathsf{inv} \land \mathsf{E}$ | `inv` não tem estados de erro |

    Os dois primeiros são os do `induction_always` da ficha 8 e o terceiro é o `mais_forte(inv, seguro)` do TP2. `linha(S, f)` faz o $f'$ (troca `S['X']` por `S['Xp']`). Todos os invariantes já vêm como fórmulas sobre `S['X']`: os do PDR passaram pelo `para_bool` e os do `itp_mc` pelo `rename`.
    """
    )
    return


@app.cell
def _(is_unsat, z3):
    def linha(S, f):
        # f' : troca cada variável de S['X'] pela de S['Xp']
        pares = []
        for v in S['nomes']:
            pares.append((S['X'][v], S['Xp'][v]))
        return z3.substitute(f, pares)


    def e_invariante(S, inv):
        # os três testes de insatisfazibilidade do enunciado; inv é um invariante que separa I de E se os três derem True
        testes = {}
        testes['I → inv'] = is_unsat(z3.And(S['I'], z3.Not(inv)))
        testes['indutivo'] = is_unsat(z3.And(inv, S['T'], z3.Not(linha(S, inv))))
        testes['exclui E'] = is_unsat(z3.And(inv, S['E']))
        return testes


    def todos(testes):
        # True se todos os testes do dicionário passaram
        return all(testes.values())
    return e_invariante, todos


@app.cell
def _(anel, e_invariante, inv_ref, itp_res, mo, pdr_inv, seguro, todos, z3):
    # (nome, N, fórmula, o que se espera); os controlos mostram que cada teste consegue falhar
    _casos = []
    for _N in [2, 3]:
        _S = anel(_N)
        if _N in pdr_inv:
            _casos.append(('PDR', _N, pdr_inv[_N], 'passa'))
        for _esp in [True, False]:
            _res, _nm, _x, _ = itp_res[(_N, _esp)]
            if _res == 'safe':
                if _esp:
                    _casos.append(('itp_mc com espera', _N, _x, 'passa'))
                else:
                    _casos.append(('itp_mc sem espera', _N, _x, '—'))
        _casos.append(('inv_ref (à mão)', _N, inv_ref(_S, _S['X']), 'passa'))
        _casos.append(('controlo: ¬E', _N, seguro(_S, _S['X']), 'falha indutivo'))
        _casos.append(('controlo: True', _N, z3.BoolVal(True), 'falha exclui E'))
    _linhas = []
    for (_nome, _N, _f, _esperado) in _casos:
        _t = e_invariante(anel(_N), _f)
        _l = {'invariante': _nome, 'N': _N}
        _l.update(_t)
        _l['passa'] = todos(_t)
        _l['esperado'] = _esperado
        _linhas.append(_l)
    mo.ui.table(_linhas, selection=None, page_size=20)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    **Leitura.** Os invariantes do PDR e do `itp_mc` com espera passam os três testes: são invariantes indutivos que separam $\mathsf{I}$ de $\mathsf{E}$. O do `itp_mc` sem espera passa os dois primeiros e falha `exclui E` (aconteceu em todas as nossas corridas): tem estados de erro, inalcançáveis. O sistema é seguro na mesma, e o algoritmo só concluiu "safe" porque já tinha testado que não há caminhos curtos até ao erro, mas esse $S$ sozinho não é uma prova. É por isso que se usa a espera.

    Na alínea 3 foi usado o Claude (LLM). Conversa: https://claude.ai/share/6548d520-057e-49f3-b5fb-eaede3269e63
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 4 — variante com regeneração do testemunho

    `anel(N, regenera=True)` junta a regra **regenerar**: um processo à espera e sem testemunho cria um ($w_i \land \neg t_i \to t_i' = \mathtt{True}$). A ideia é recuperar um testemunho perdido, mas o processo não tem forma de saber se ele se perdeu: se outro processo o tiver, passam a existir dois, e os dois donos podem entrar na secção crítica ao mesmo tempo. A tabela da alínea 1 mostra que o erro passa a ser alcançável, a 5 transições do início.

    **BMC.** `bmc(S, K)` segue o `bmc_always` da ficha 7: para $k = 0, 1, \dots, K$ cria as cópias $X_0, \dots, X_k$ e testa $\mathsf{I}(X_0) \land \mathsf{T}(X_0, X_1) \land \dots \land \mathsf{T}(X_{k-1}, X_k) \land \mathsf{E}(X_k)$ num solver novo. Devolve o traço do primeiro $k$ que dá `sat`, que é o mais curto, ou `None`. `descreve` (alínea 1) diz a regra e o processo de cada passo. `e_traco(S, traco)` verifica se um traço é mesmo do SFOTS: junta às restrições do `bmc` os valores do traço (começa em $\mathsf{I}$, cada passo satisfaz $\mathsf{T}$, acaba em $\mathsf{E}$) e pede ao solver que confirme que são satisfazíveis.
    """
    )
    return


@app.cell
def _(ler_traco, z3):
    def bmc(S, K):
        """BMC: procura um traço de erro com 0, 1, ..., K transições e devolve o mais curto (ou None)."""
        for k in range(K + 1):                     # k = número de transições do traço
            s = z3.Solver()
            X = []                                 # X[0], ..., X[k]: k+1 cópias das variáveis
            for i in range(k + 1):
                X.append(S['declare'](i))
            constraints = []
            constraints.append(S['init'](X[0]))    # I(X0)
            for i in range(k):
                constraints.append(S['trans'](X[i], X[i + 1]))   # T(Xi, Xi+1)
            constraints.append(S['error'](X[k]))   # E(Xk): o último estado é de erro
            s.add(z3.And(constraints))
            if s.check() == z3.sat:                # o 1.º k com sat dá o traço mais curto
                return ler_traco(s.model(), X)
        return None
    return (bmc,)


@app.cell
def _(z3):
    def e_traco(S, traco):
        """Confirma que o traço começa em I, segue T em cada passo e acaba em E."""
        if not traco:                              # lista vazia: não há traço para verificar
            return False
        n = len(traco) - 1                         # número de transições
        s = z3.Solver()
        X = []
        for i in range(n + 1):
            X.append(S['declare'](i))
        constraints = []
        constraints.append(S['init'](X[0]))
        for i in range(n):
            constraints.append(S['trans'](X[i], X[i + 1]))
        constraints.append(S['error'](X[n]))
        for i in range(n + 1):                     # fixa cada variável no valor que tem no traço
            for v in X[i]:
                constraints.append(X[i][v] == traco[i][v])
        s.add(z3.And(constraints))
        return s.check() == z3.sat
    return (e_traco,)


@app.cell
def _(anel, bmc, descreve, mo):
    _S = anel(2, regenera=True)
    _traco = bmc(_S, 10)
    _regras = ['(estado inicial)'] + descreve(_S, _traco)
    _linhas = []
    for _k in range(len(_traco)):
        _linha = {'estado': _k, 'regra que levou a este estado': _regras[_k]}
        _linha.update(_traco[_k])
        _linhas.append(_linha)
    mo.vstack([
        mo.md('Traço de erro mais curto com $N = 2$: ' + str(len(_traco) - 1) + ' transições.'),
        mo.ui.table(_linhas, selection=None),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""**Os algoritmos da alínea 3 também detetam a insegurança.** O PDR devolve `unsat` e um caminho de locais (`system → do → ... → error`), que o `concretiza` do professor preenche com valores 0/1; `traco_do_pdr` passa-os a `True`/`False`, sem o primeiro estado (o de `system`, anterior ao início) e sem o último (o de `error`, que repete o anterior). O `itp_mc` devolve `unsafe`, o par $(n, m)$ em que parou e o traço do `contraex`.""")
    return


@app.cell
def _(z3):
    # cópia do pdr_lia.py do professor, sem nenhuma mudança
    def concretiza(S, caminho):
        """Valores concretos ao longo do caminho do contra-exemplo (BMC sobre esse caminho)."""
        E = [[z3.Int(f"{n}_{i}") for n in S.nomes] for i in range(len(caminho))]
        s = z3.Solver()
        for i, e in enumerate(zip(caminho, caminho[1:])):
            s.add(z3.substitute(S.ramos[e], *zip(S.X, E[i]), *zip(S.Xp, E[i + 1])))
        if s.check() != z3.sat:
            return None
        m = s.model()
        return [{"local": caminho[i],
                 **{n: m.eval(v, model_completion=True).as_long() for n, v in zip(S.nomes, E[i])}}
                for i in range(len(caminho))]
    return (concretiza,)


@app.cell
def _(concretiza):
    def traco_do_pdr(S, cfa, caminho):
        """Passa o caminho de locais que o PDR devolve para um traço de estados com True/False."""
        est = concretiza(cfa, caminho)
        traco = []
        for k in range(1, len(est) - 1):           # sem o estado de system e sem o de error
            e = {}
            for v in S['nomes']:
                assert est[k][v] in (0, 1), 'valor inesperado em ' + v + ': ' + str(est[k][v])
                e[v] = (est[k][v] == 1)
            traco.append(e)
        return traco
    return (traco_do_pdr,)


@app.cell
def _(PDR, anel, cfa_anel, itp_mc, mo, traco_do_pdr):
    _S = anel(2, regenera=True)
    _cfa = cfa_anel(_S)
    _pdr = PDR(_cfa, usar_mbp=False, max_N=40, max_passos=100000)
    _res_pdr, _caminho = _pdr.resolve()
    _linha_pdr = {'algoritmo': 'PDR', 'resultado': _res_pdr, 'onde parou': str(_pdr.N) + ' frames'}
    if _res_pdr == 'unsat':
        _linha_pdr['transições do traço'] = len(traco_do_pdr(_S, _cfa, _caminho)) - 1
    _res_itp, _nm, _x, _ = itp_mc(_S)
    _linha_itp = {'algoritmo': 'itp_mc', 'resultado': _res_itp, 'onde parou': '(n,m) = ' + str(_nm)}
    if _res_itp == 'unsafe':
        _linha_itp['transições do traço'] = len(_x) - 1
    mo.ui.table([_linha_pdr, _linha_itp], selection=None)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Alínea 5 — comparação para $N$ crescente

    Para cada $N$ e cada variante correm os três algoritmos, com as configurações das alíneas anteriores:

    - **PDR**: `PDR(cfa_anel(S), usar_mbp=False, max_N=40, max_passos=100000)`, com um limite de 300 s (`PDRcomTempo`, uma subclasse que só acrescenta o relógio); as iterações são os frames;
    - **interpolantes**: `itp_mc(S, espera=True, max_iter=60, max_maj=30, limite=300)`; as iterações são os pares $(n, m)$ visitados;
    - **Spacer**: as mesmas CHC's que o PDR resolve, entregues ao Spacer com 300 s (`spacer_stats`); as iterações são a profundidade máxima (`SPACER max depth`).

    **Dimensão do invariante**, medida já em `Bool` e da mesma forma nos três: `partes` é o número de lemas ou cláusulas (os filhos do `And` de topo) ou, no `itp_mc`, de disjuntos (os filhos do `Or` de topo); `nós` é o número de nós da fórmula. As duas últimas colunas dizem como se verificou cada resultado (`e_invariante` ou `e_traco`) e se passou; o Spacer não devolve traço, por isso as suas linhas inseguras não têm verificação.

    **Tempos.** Medidos com `time.perf_counter()`, com o anel já construído; incluem construir o CFA ou as CHC's. Quando um método passa de 60 s num $N$, deixa de correr nos $N$ seguintes dessa variante.
    """
    )
    return


@app.cell
def _(z3):
    # cópia do spacer do pdr_lia.py, com três mudanças: o nome, o parâmetro S passa a cfa e o return,
    # que devolve também s.statistics()
    def spacer_stats(cfa, timeout_ms=10_000):
        """O mesmo sistema de CHC's entregue ao Spacer (cfa é o CFA de cfa_anel)."""
        P = {l: z3.Function("P_" + l, *[z3.IntSort()] * len(cfa.X), z3.BoolSort()) for l in cfa.locais}
        s = z3.SolverFor("HORN")
        s.set("timeout", timeout_ms)
        s.add(z3.ForAll(cfa.X, P[cfa.init](*cfa.X)))
        for (a, b), tau in cfa.ramos.items():
            s.add(z3.ForAll(cfa.X + cfa.Xp, z3.Implies(z3.And(P[a](*cfa.X), tau), P[b](*cfa.Xp))))
        s.add(z3.ForAll(cfa.X, z3.Implies(P[cfa.error](*cfa.X), False)))
        r = s.check()
        inv = None
        if r == z3.sat:
            m = s.model()
            inv = {l: z3.simplify(m.eval(P[l](*cfa.X))) for l in cfa.locais}
        return str(r), inv, s.statistics()


    def estatistica(st, chave):
        """Lê uma estatística do z3 (por exemplo 'SPACER max depth'); devolve 0 se a chave não existir."""
        # o z3 omite os contadores que ficaram a zero
        if chave in st.keys():
            return st.get_key_value(chave)
        return 0
    return estatistica, spacer_stats


@app.cell
def _(
    PDR,
    anel,
    cfa_anel,
    e_invariante,
    e_traco,
    estatistica,
    itp_mc,
    para_bool,
    partes,
    spacer_stats,
    tamanho,
    time,
    todos,
    traco_do_pdr,
    z3,
):
    def linha_vazia(N, regenera, metodo):
        """Linha da tabela da alínea 5 com todos os campos por preencher."""
        return {'N': N, 'variante': nome_variante(regenera), 'método': metodo,
                'resultado': '', 'tempo (s)': None, 'iterações': None, 'detalhe': '',
                'partes': None, 'nós': None, 'verificação': '', 'passou': None}


    def preenche_seguro(dados, S, inv):
        """Preenche uma linha segura: dimensão do invariante e e_invariante."""
        dados['resultado'] = 'seguro'
        dados['partes'] = partes(inv)
        dados['nós'] = tamanho(inv)
        dados['verificação'] = 'e_invariante'
        dados['passou'] = todos(e_invariante(S, inv))


    class TempoEsgotado(Exception):
        """O PDR passou do limite de tempo."""
        pass


    class PDRcomTempo(PDR):
        """O PDR do pdr_lia.py sem mudanças, mais um limite de tempo: antes de cada pergunta ao z3 vê o relógio."""
        def __init__(self, cfa, limite_s, **opcoes):
            super().__init__(cfa, **opcoes)        # tudo o resto é o PDR do professor
            self.limite_s = limite_s
            self.t0 = time.perf_counter()

        def tem_predecessor(self, cubo, l, i):
            if time.perf_counter() - self.t0 > self.limite_s:
                raise TempoEsgotado
            return super().tem_predecessor(cubo, l, i)


    def corre_pdr(N, regenera):
        """Corre o PDR no anel com N processos e devolve a linha da tabela, já verificada."""
        S = anel(N, regenera)
        t0 = time.perf_counter()
        cfa = cfa_anel(S)
        pdr = PDRcomTempo(cfa, 300, usar_mbp=False, max_N=40, max_passos=100000)
        try:
            res, testemunha = pdr.resolve()
        except TempoEsgotado:
            res, testemunha = 'timeout', None
        dados = linha_vazia(N, regenera, 'PDR')
        dados['tempo (s)'] = time.perf_counter() - t0
        dados['iterações'] = pdr.N                 # frames
        dados['detalhe'] = str(pdr.passos) + ' obrigações'
        if res == 'sat':                           # testemunha é o invariante por local
            preenche_seguro(dados, S, para_bool(S, testemunha['do']))
        elif res == 'unsat':                       # testemunha é o caminho de locais até ao erro
            dados['resultado'] = 'inseguro'
            dados['verificação'] = 'e_traco'
            dados['passou'] = e_traco(S, traco_do_pdr(S, cfa, testemunha))
        elif res == 'timeout':
            dados['resultado'] = 'timeout'
        else:
            dados['resultado'] = 'sem resposta'    # chegou ao limite de frames ou de obrigações
        return dados


    def corre_itp(N, regenera):
        """Corre o itp_mc no anel com N processos e devolve a linha da tabela, já verificada."""
        S = anel(N, regenera)
        t0 = time.perf_counter()
        res, nm, x, cont = itp_mc(S, espera=True, max_iter=60, max_maj=30, limite=300)
        dados = linha_vazia(N, regenera, 'itp_mc')
        dados['tempo (s)'] = time.perf_counter() - t0
        dados['iterações'] = cont['iterações']     # pares (n,m)
        dados['detalhe'] = '(n,m) = ' + str(nm) + ', ' + str(cont['interpolantes']) + ' interpolantes'
        if res == 'safe':                          # x é o invariante (um Or)
            preenche_seguro(dados, S, z3.simplify(x))
        elif res == 'unsafe':                      # x é o traço do contraex
            dados['resultado'] = 'inseguro'
            dados['verificação'] = 'e_traco'
            dados['passou'] = e_traco(S, x)
        else:
            dados['resultado'] = 'sem resposta'    # passou dos 60 pares ou dos 300 s
        return dados


    def corre_spacer(N, regenera):
        """Corre o Spacer no anel com N processos e devolve a linha da tabela, já verificada."""
        S = anel(N, regenera)
        t0 = time.perf_counter()
        cfa = cfa_anel(S)
        res, inv, st = spacer_stats(cfa, timeout_ms=300_000)
        dados = linha_vazia(N, regenera, 'Spacer')
        dados['tempo (s)'] = time.perf_counter() - t0
        dados['iterações'] = estatistica(st, 'SPACER max depth')       # profundidade
        dados['detalhe'] = str(estatistica(st, 'SPACER num queries')) + ' queries'
        if res == 'sat':                           # inv é o invariante por local
            preenche_seguro(dados, S, para_bool(S, inv['do']))
        elif res == 'unsat':                       # o Spacer não devolve o traço
            dados['resultado'] = 'inseguro'
        elif dados['tempo (s)'] >= 300:
            dados['resultado'] = 'timeout'
        else:
            dados['resultado'] = 'sem resposta'
        return dados
    return corre_itp, corre_pdr, corre_spacer, linha_vazia


@app.cell
def _(mo):
    n_max = mo.ui.slider(2, 8, value=4, label='N máximo', show_value=True)
    botao_comparacao = mo.ui.run_button(label='Correr a comparação')
    mo.vstack([n_max, botao_comparacao,
               mo.md('_Com N máximo = 4 demora cerca de 1 minuto; o PDR na variante com regeneração é o mais lento._')])
    return botao_comparacao, n_max


@app.cell
def _(
    botao_comparacao,
    corre_itp,
    corre_pdr,
    corre_spacer,
    linha_vazia,
    mo,
    n_max,
):
    # sem o botão, tabela_comparacao fica None (em vez de mo.stop): assim as células que dependem dela
    # correm na mesma e dizem que falta carregar no botão, em vez de ficarem por correr
    if not botao_comparacao.value:
        tabela_comparacao = None
        _saida = mo.md('_Carregue em **Correr a comparação**._')
    else:
        _limite = 60                                       # segundos: acima disto o método deixa de correr nos N seguintes
        _corre = {'PDR': corre_pdr, 'itp_mc': corre_itp, 'Spacer': corre_spacer}
        _linhas = []
        for _reg in [False, True]:
            _parados = []                                  # métodos que já passaram do limite nesta variante
            for _N in range(2, n_max.value + 1):
                for _metodo in ['PDR', 'itp_mc', 'Spacer']:
                    if _metodo in _parados:
                        _l = linha_vazia(_N, _reg, _metodo)
                        _l['resultado'] = 'saltado'        # não correu: num N anterior já tinha passado dos 60 s
                        _linhas.append(_l)
                        continue
                    try:
                        _l = _corre[_metodo](_N, _reg)
                    except Exception as _e:                # um erro não pára o varrimento: fica registado na tabela
                        _l = linha_vazia(_N, _reg, _metodo)
                        _l['resultado'] = 'erro'
                        _l['detalhe'] = type(_e).__name__ + ': ' + str(_e)
                    _linhas.append(_l)
                    if _l['tempo (s)'] is not None and _l['tempo (s)'] > _limite:
                        _parados.append(_metodo)
        tabela_comparacao = _linhas
        _mostrar = []                                      # cópia só para mostrar, com o tempo arredondado
        for _l in tabela_comparacao:
            _c = dict(_l)
            if _c['tempo (s)'] is not None:
                _c['tempo (s)'] = round(_c['tempo (s)'], 3)
            _mostrar.append(_c)
        _saida = mo.ui.table(_mostrar, selection=None, page_size=50)
    _saida
    return (tabela_comparacao,)


@app.function
def concordancia(tabela):
    """Uma linha por (N, variante): o resultado de cada método e se os que responderam concordam."""
    casos = {}                                    # (N, variante) -> lista de (método, resultado)
    for l in tabela:
        chave = (l['N'], l['variante'])           # um tuplo pode ser chave de um dicionário
        if chave not in casos:
            casos[chave] = []
        casos[chave].append((l['método'], l['resultado']))
    linhas = []
    for chave in casos:
        respostas = []                            # só 'seguro' e 'inseguro' contam para a concordância
        textos = []
        for (metodo, resultado) in casos[chave]:
            textos.append(metodo + ': ' + resultado)
            if resultado == 'seguro' or resultado == 'inseguro':
                respostas.append(resultado)
        iguais = True
        for r in respostas:
            if r != respostas[0]:
                iguais = False
        linhas.append({'N': chave[0], 'variante': chave[1], 'resultados': ', '.join(textos),
                       'respostas': len(respostas), 'concordam': iguais})
    return linhas


@app.cell
def _(mo, tabela_comparacao):
    mo.stop(tabela_comparacao is None, mo.md('_A concordância aparece depois de correr a comparação._'))
    mo.ui.table(concordancia(tabela_comparacao), selection=None)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    **Conclusões** (corrida de referência com $N$ até 6; os tempos dependem da máquina).

    - **Resultado.** Os três algoritmos concordam em todos os casos, e todos os invariantes e traços passam na verificação: a variante segura é segura e a variante com regeneração é insegura, para todos os $N$.
    - **Tempo.** O Spacer é o mais rápido em todos os casos, seguido do `itp_mc`. O PDR do `pdr_lia.py` é o mais lento e o que cresce mais depressa, sobretudo na variante insegura: com regeneração leva 2 s com $N = 2$, 37 s com $N = 4$ e 95 s com $N = 5$. Com `usar_mbp=False`, cada obrigação é um só estado concreto, e o número de obrigações cresce com o espaço de estados (de 72 para 752).
    - **Iterações.** Os frames do PDR e a profundidade do Spacer crescem devagar (de 5 para 8). Na variante segura, o `itp_mc` precisa de 5 a 9 pares $(n, m)$. Com regeneração, encontra sempre o erro no par $(3, 2)$: o traço mais curto tem 5 transições, e $(3,2)$ é o primeiro par com $n + m = 5$.
    - **Dimensão do invariante.** O Spacer dá os invariantes mais pequenos (125 nós com $N = 6$), próximos do argumento informal. O PDR dá mais lemas, mas curtos (53 lemas e 224 nós com $N = 6$). O `itp_mc` dá poucos disjuntos (2 a 4), mas cada um repete as mesmas cláusulas, e é o maior em nós (1028 com $N = 6$).
    - **Limite.** Por omissão a tabela vai até $N = 4$, onde todos respondem em menos de 40 s. A partir de $N = 5$, o PDR na variante com regeneração passa do minuto e, pela regra dos 60 s, deixa de correr. O `itp_mc` e o Spacer continuam abaixo dos 6 s até $N = 6$.

    Nas alíneas 4 e 5 foi usado o Claude (LLM). Conversa: https://claude.ai/share/6548d520-057e-49f3-b5fb-eaede3269e63
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ## Validação

    Testes automáticos pedidos no enunciado, mais um teste ao próprio SFOTS. A referência independente é a BFS `alcancaveis` (alínea 1), que só usa as regras escritas em Python (`sucessores_py`), sem z3. Cada tabela tem uma linha por teste, com o esperado, o obtido e `ok`; por cima vem um resumo verde se tudo passou e vermelho se não.

    | bloco | o que se testa |
    |---|---|
    | SFOTS | $N = 2, 3$, as duas variantes, todos os $2^{3N}$ estados: $\mathsf{I}$ e $\mathsf{E}$ do z3 contra `estado_inicial` e `e_erro`; os sucessores pela $\mathsf{T}$ do z3 (enumerados com o solver) contra os do `sucessores_py` |
    | algoritmos | PDR, `itp_mc` e Spacer (pelos `corre_*` da alínea 5) contra a BFS, com $N = 2, 3$ e as duas variantes; todos os invariantes passam no `e_invariante` e todos os traços no `e_traco` |
    | BMC | o traço do `bmc` passa no `e_traco`, cada passo é uma regra do `sucessores_py` e tem o comprimento mínimo dado pela BFS; na variante segura, `bmc` com $K$ = profundidade máxima da BFS dá `None`, o que aí já é uma prova |
    | $k$-indução | variante segura com $N = 2$ dá PROVADA; com regeneração, o caso base dá FALSA com $k$ = distância + 1 e não antes |
    | alínea 5 | só depois do botão: em cada $(N, \text{variante})$ os três concordam entre si e com a BFS ($N \le 6$), e nenhuma verificação falhou |
    """
    )
    return


@app.function
def linha_teste(bloco, caso, esperado, obtido):
    """Uma linha das tabelas de validação."""
    return {'teste': bloco, 'caso': caso, 'esperado': str(esperado), 'obtido': str(obtido),
            'ok': esperado == obtido}


@app.cell
def _(mo):
    def mostra_testes(linhas):
        # tabela de testes com um resumo por cima (verde se todos passaram)
        falhados = []
        for l in linhas:
            if not l['ok']:
                falhados.append(l)
        if falhados:
            topo = mo.callout(mo.md('**' + str(len(falhados)) + ' de ' + str(len(linhas)) + ' testes falharam.**'), kind='danger')
        else:
            topo = mo.callout(mo.md('**Os ' + str(len(linhas)) + ' testes passaram.**'), kind='success')
        return mo.vstack([topo, mo.ui.table(linhas, selection=None, page_size=40)])
    return (mostra_testes,)


@app.cell
def _(
    anel,
    e_erro,
    estado_inicial,
    itertools,
    mostra_testes,
    nomes_para_valores,
    sucessores_py,
    z3,
):
    _linhas = []
    for _N in [2, 3]:
        for _reg in [False, True]:
            _S = anel(_N, _reg)
            _caso = 'N = ' + str(_N) + ', ' + nome_variante(_reg)
            _sol = z3.Solver()
            _sol.add(_S['T'])
            _erros_I = 0
            _erros_E = 0
            _erros_T = 0
            for _bits in itertools.product([False, True], repeat=3 * _N):   # todos os estados
                _lits = []
                for _k in range(len(_S['nomes'])):
                    _x = _S['X'][_S['nomes'][_k]]
                    _lits.append(_x if _bits[_k] else z3.Not(_x))
                # I e E: o valor que o z3 lhes dá neste estado contra o Python
                _vals = nomes_para_valores(_S, _bits)
                _vI = z3.is_true(z3.simplify(z3.substitute(_S['I'], _vals)))
                _vE = z3.is_true(z3.simplify(z3.substitute(_S['E'], _vals)))
                if _vI != (_bits == estado_inicial(_N)):
                    _erros_I = _erros_I + 1
                if _vE != e_erro(_N, _bits):
                    _erros_E = _erros_E + 1
                # sucessores: enumera os modelos de T com X fixo e compara com o sucessores_py
                _z3_suc = set()
                _sol.push()
                _sol.add(_lits)
                while _sol.check() == z3.sat:
                    _m = _sol.model()
                    _seg = []
                    for _v in _S['nomes']:
                        _seg.append(z3.is_true(_m.eval(_S['Xp'][_v], model_completion=True)))
                    _seg = tuple(_seg)
                    _z3_suc.add(_seg)
                    _bloq = []
                    for _k in range(len(_S['nomes'])):
                        _bloq.append(_S['Xp'][_S['nomes'][_k]] != z3.BoolVal(_seg[_k]))
                    _sol.add(z3.Or(_bloq))             # bloqueia este sucessor e procura outro
                _sol.pop()
                _py_suc = set()
                for (_regra, _i, _t) in sucessores_py(_N, _bits, _reg):
                    _py_suc.add(_t)
                if _z3_suc != _py_suc:
                    _erros_T = _erros_T + 1
            _linhas.append(linha_teste('SFOTS: I', _caso, 0, _erros_I))
            _linhas.append(linha_teste('SFOTS: E', _caso, 0, _erros_E))
            _linhas.append(linha_teste('SFOTS: sucessores de T', _caso, 0, _erros_T))
    mostra_testes(_linhas)
    return


@app.cell
def _(
    anel,
    bmc,
    corre_itp,
    corre_pdr,
    corre_spacer,
    descreve,
    e_traco,
    k_inducao,
    mostra_testes,
    procura_k,
    resumo_bfs,
):
    _linhas = []
    for _N in [2, 3]:
        for _reg in [False, True]:
            _caso = 'N = ' + str(_N) + ', ' + nome_variante(_reg)
            _ref = resumo_bfs(_N, _reg)
            _esperado = 'inseguro' if _ref['erro alcançável'] else 'seguro'
            # os três algoritmos contra a BFS, e a verificação de cada resultado
            for _corre in [corre_pdr, corre_itp, corre_spacer]:
                _l = _corre(_N, _reg)
                _linhas.append(linha_teste(_l['método'] + ': resultado', _caso, _esperado, _l['resultado']))
                if _l['verificação']:
                    _linhas.append(linha_teste(_l['método'] + ': ' + _l['verificação'], _caso, True, _l['passou']))
            # BMC
            _S = anel(_N, _reg)
            if _ref['erro alcançável']:
                _tr = bmc(_S, _ref['transições até ao erro'] + 2)
                _linhas.append(linha_teste('bmc: transições do traço', _caso, _ref['transições até ao erro'],
                                           None if _tr is None else len(_tr) - 1))
                if _tr is not None:
                    _linhas.append(linha_teste('bmc: e_traco', _caso, True, e_traco(_S, _tr)))
                    _linhas.append(linha_teste('bmc: passos com regra (sucessores_py)', _caso, True,
                                               '?' not in descreve(_S, _tr)))
                # k-indução: o caso base só encontra o erro a partir de k = distância + 1
                _d = _ref['transições até ao erro']
                _linhas.append(linha_teste('k-indução, k = distância', _caso, False,
                                           k_inducao(_S, _d)['conclusao'] == 'FALSA'))
                _linhas.append(linha_teste('k-indução, k = distância + 1', _caso, 'FALSA',
                                           k_inducao(_S, _d + 1)['conclusao']))
            else:
                _linhas.append(linha_teste('bmc com K = profundidade da BFS', _caso, None,
                                           bmc(_S, _ref['profundidade máxima'])))
                if _N == 2:
                    _linhas.append(linha_teste('k-indução (procura_k até 10)', _caso, 'PROVADA',
                                               procura_k(_S, 10)[-1]['conclusao']))
    mostra_testes(_linhas)
    return


@app.cell
def _(mo, mostra_testes, resumo_bfs, tabela_comparacao):
    # os testes da alínea 5 precisam da tabela, que só existe depois do botão
    mo.stop(tabela_comparacao is None,
            mo.callout(mo.md('Os testes da alínea 5 só correm depois de carregar em **Correr a comparação** (alínea 5).'), kind='warn'))
    _casos = {}                                        # (N, variante) -> lista de linhas
    for _l in tabela_comparacao:
        _chave = (_l['N'], _l['variante'])
        if _chave not in _casos:
            _casos[_chave] = []
        _casos[_chave].append(_l)
    _linhas = []
    for (_N, _var) in _casos:
        _caso = 'N = ' + str(_N) + ', ' + _var
        _respostas = []
        for _l in _casos[(_N, _var)]:
            if _l['resultado'] in ('seguro', 'inseguro'):
                _respostas.append(_l['resultado'])
            if _l['passou'] is not None:
                _linhas.append(linha_teste(_l['método'] + ': ' + _l['verificação'], _caso, True, _l['passou']))
        _linhas.append(linha_teste('os que responderam concordam', _caso, True, len(set(_respostas)) <= 1))
        if _N <= 6 and _respostas:
            _ref = resumo_bfs(_N, _var == 'regeneração')
            _linhas.append(linha_teste('resposta = BFS', _caso, 'inseguro' if _ref['erro alcançável'] else 'seguro',
                                       _respostas[0]))
    mostra_testes(_linhas)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Para a realização dos testes usamos a LLM CLAUDE

    link para a conversa : https://claude.ai/share/efd916c1-44e9-4b53-86cc-597fd9043a90
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""conversas do claude André Marques : https://claude.ai/share/6548d520-057e-49f3-b5fb-eaede3269e63""")
    return


if __name__ == "__main__":
    app.run()
