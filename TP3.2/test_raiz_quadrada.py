# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo",
#     "pysmt",
#     "z3-solver",
# ]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import copy
    import html
    import io
    import json
    import math
    import re
    import time
    import unittest
    from unittest import mock

    import marimo as mo
    import z3
    from pysmt.shortcuts import BV, Bool, Iff, Int, is_valid
    from pysmt.shortcuts import And as PAnd

    import raiz_quadrada as rq
    from raiz_quadrada import (
        K_MAX,
        b_maximo,
        chc_para_texto,
        chc_pos,
        chc_pre,
        chc_ranking,
        correr_spacer,
        declarar_estado,
        desenhar_cfa,
        detetar_inseguro,
        executar_concreto,
        experiencias_spacer,
        funcao_ranking,
        iterar_transformador,
        lookahead_minimo,
        menor_input_com_erro,
        ops_dominio,
        pos_condicao,
        provar_inseguro,
        provar_seguro,
        provar_seguro_para_todo_w,
        resumir_resultados,
        solve_horn,
        system_k,
        tabela,
        termina_lookahead,
        transformador_loop,
        transicoes,
        valido,
        vc_gen,
        verificar_assert,
    )

    ARESTAS = {("system", "loop"), ("loop", "body"), ("loop", "stop"),
               ("body", "soma"), ("soma", "loop"), ("soma", "error")}


@app.cell(hide_code=True)
def _():
    mo.md(r"""
    # Testes — raiz quadrada inteira

    Testes unitários (`unittest`) das funções de `raiz_quadrada.py`. Os testes usam $w$ pequenos
    (até 16) para a bateria correr em cerca de um minuto.

    ## Propriedades verificadas

    A ideia central é **validar o modelo simbólico contra uma referência independente**: o
    simulador concreto `executar_concreto`, que por sua vez é validado contra `math.isqrt`.
    Assim, um erro numa fórmula aparece como uma diferença entre o solver e a execução real.

    1. **Fidelidade do modelo:** cada passo de uma execução concreta satisfaz a aresta
       correspondente de `transicoes`, e só essa. O desenho do CFA tem as mesmas arestas.
    2. **Aritmética de $w$ bits:** comparações sem sinal, overflow exatamente na fronteira
       $2^w$, constantes que não cabem em $w$ bits.
    3. **Correção das três técnicas de segurança:** a deteção iterativa (wp), os dois sistemas
       de CHCs e as provas com invariante dão a mesma resposta que a força bruta, para todos
       os $B$ com $w = 4$.
    4. **Maior B:** `b_maximo` coincide com a força bruta; com $\mathsf{B}$ o programa é
       seguro e com $\mathsf{B}+1$ há um traço real até ao erro.
    5. **Terminação:** a função de ranking decresce de facto nas execuções concretas; uma
       função errada é rejeitada; o look-ahead mínimo coincide com o número de iterações.
    6. **Resultados:** a tabela final tem formato uniforme e denuncia resultados contrários
       ao esperado.

    ## Testes

    | Classe | Teste | O que verifica |
    | --- | --- | --- |
    | `TestGenerico` | `test_valido_tautologia` | `valido` dá `(True, None)` para $x + 0 = x$ |
    | `TestGenerico` | `test_valido_contraexemplo` | `valido` dá `False` e um modelo com $x \le 5$ para $x > 5$ |
    | `TestGenerico` | `test_solve_horn_ts0_seguro` | `ts0` do CHC.ipynb com $x \ge 10$: `sat`, e o invariante exclui o erro |
    | `TestGenerico` | `test_solve_horn_ts0_inseguro` | `ts0` com $x \ge 4$: `unsat` e modelo `None` |
    | `TestGenerico` | `test_solve_horn_max_unfold` | contra-exemplo de 40 passos: `unknown` com `max_unfold=10`, `unsat` sem limite |
    | `TestGenerico` | `test_vc_gen_tres_clausulas` | três cláusulas universais e o predicado `Inv` com a aridade do estado |
    | `TestGenerico` | `test_iterar_transformador_comprimento` | $k + 1$ aproximações, a primeira é a inicial |
    | `TestGenerico` | `test_iterar_transformador_ficha11` | reproduz a ficha 11: $x = 5$ seguro, $x = 17$ inseguro |
    | `TestGenerico` | `test_chc_para_texto` | uma cláusula por bloco, separadas por linha em branco |
    | `TestGenerico` | `test_tabela` | lista vazia não dá tabela; valores z3 e tuplos passam a texto; respeita `colunas` |
    | `TestSimulador` | `test_raiz_correta` | sem erro, devolve $\lfloor\sqrt n\rfloor$ e faz $r$ iterações ($w \le 10$, todos os $n$) |
    | `TestSimulador` | `test_erro_e_overflow` | o estado de erro tem mesmo $s + t \ge 2^w$; o erro é monótono em $n$ |
    | `TestModelo` | `test_comparacoes_sem_sinal` | em BitVec z3, `le(200, 1)` é falso (com sinal seria verdadeiro) |
    | `TestModelo` | `test_overflow_na_fronteira` | nas 4 combinações: overflow em $(2^w - 1) + 1$, não em $(2^w - 2) + 1$ |
    | `TestModelo` | `test_input_com_b_grande` | `input` aceita $b \ge 2^w$ sem erro e admite todos os $n$ |
    | `TestModelo` | `test_combinacao_invalida` | `ops_dominio` com domínio inválido dá `ValueError` |
    | `TestModelo` | `test_declarar_estado` | ordem `n, r, s, t`; pySMT aceita `int` e `bv` no mesmo processo |
    | `TestModelo` | `test_transicoes_arestas` | `transicoes` tem exatamente as 6 arestas do CFA |
    | `TestModelo` | `test_transicoes_vs_simulador` | z3 e pySMT, `bv` e `int`: cada passo concreto satisfaz a sua aresta e nenhuma outra |
    | `TestModelo` | `test_desenhar_cfa_arestas` | as arestas do diagrama são as chaves de `transicoes` |
    | `TestWp` | `test_um_desdobramento` | $\mathsf{loop}_1$ é «entra e transborda» (segurança) e «sai já» (terminação) |
    | `TestWp` | `test_detetar_inseguro_vs_simulador` | todos os $B$ com $w = 4$: deteção certa, $n$ real e $k$ mínimo |
    | `TestWp` | `test_system_k` | com $k$ grande, `system_k` é satisfazível com $\mathsf{B}+1$ e não com $\mathsf{B}$ |
    | `TestCHC` | `test_pos_condicao_exata` | verdadeira sse $r = \lfloor\sqrt n\rfloor$, também com $r$ grande em BitVec |
    | `TestCHC` | `test_numero_de_clausulas` | 5 cláusulas em `pre` e `pos`, 6 com o `assert` |
    | `TestCHC` | `test_pre_pos_vs_forca_bruta` | todos os $B$ com $w = 4$, `bv` e `int`: `unsat` sse há erro |
    | `TestCHC` | `test_correr_spacer` | chaves, leitura de `sat`/`unsat`, invariante só com `sat`, `ValueError` |
    | `TestCHC` | `test_experiencias_spacer_poda` | um par que dá `unknown` não volta a ser corrido nos $w$ seguintes |
    | `TestB` | `test_b_vs_forca_bruta` | `b_maximo(w)` igual a `menor_input_com_erro(w)`, $w = 2 \ldots 14$ |
    | `TestB` | `test_seguro_com_b` | as 4 condições de `provar_seguro` com $\mathsf{B}$, `bv` e `int`, até $w = 16$ |
    | `TestB` | `test_b_mais_1_nao_fecha` | com $\mathsf{B}+1$ a condição `safety` falha |
    | `TestB` | `test_para_todo_w` | as 4 condições de `provar_seguro_para_todo_w` |
    | `TestB` | `test_inseguro_com_b_mais_1` | traço de `system` a `error`, com $n < b$ e erro confirmado pelo simulador |
    | `TestB` | `test_inseguro_com_b` | com $\mathsf{B}$ não há traço (`None`, inconclusivo) |
    | `TestB` | `test_k_max` | $w = 14$: `None` com `K_MAX`, `True` com `k_max` suficiente |
    | `TestB` | `test_assert` | `verificar_assert` com $\mathsf{B}$ em `bv` e `int` |
    | `TestTerminacao` | `test_ranking_decresce_concreto` | $V \ge 0$ e $V$ decresce em cada iteração concreta |
    | `TestTerminacao` | `test_chc_ranking` | `sat` com $\mathsf{B}$ e com $2^w$, `bv` e `int` |
    | `TestTerminacao` | `test_chc_ranking_errada` | com $V = s$ (que cresce) dá `unsat` |
    | `TestTerminacao` | `test_lookahead_minimo` | igual ao maior número de iterações + 1 ($w = 2 \ldots 10$) |
    | `TestTerminacao` | `test_lookahead_insuficiente` | com $k - 1$ há contra-exemplo, e ele precisa mesmo de $k - 1$ iterações |
    | `TestTerminacao` | `test_lookahead_com_erro` | com $B = 2^w$: termina se o erro contar como fim, não termina sempre em `stop` |
    | `TestResultados` | `test_tudo_none` | sem resultados devolve `[]` |
    | `TestResultados` | `test_formato` | uma linha por resultado, todas com as mesmas chaves, sem alterar as entradas |
    | `TestResultados` | `test_deteta_resultado_errado` | um resultado contrário ao esperado dá `✗`; um inconclusivo dá `—` |
    | `TestResultados` | `test_maior_b` | secção 8: `B(w)` diferente da força bruta dá `✗`, mesmo com uma prova inconclusiva; uma prova `None` sozinha dá `—` |
    """)
    return


@app.function
def traco_concreto(n, w):
    """Execução concreta com aritmética de w bits, como lista de (local, (n, r, s, t)).
    Escrita à parte do código testado, para servir de referência independente."""
    M = 2 ** w
    r, s, t = 0, 1, 1
    traco = [("system", (n, 0, 0, 0)), ("loop", (n, r, s, t))]
    while s <= n:
        traco.append(("body", (n, r, s, t)))
        r, t = (r + 1) % M, (t + 2) % M
        traco.append(("soma", (n, r, s, t)))
        if s + t >= M:
            traco.append(("error", (n, r, s, t)))
            return traco
        s = s + t
        traco.append(("loop", (n, r, s, t)))
    traco.append(("stop", (n, r, s, t)))
    return traco


@app.function
def avaliar(biblioteca, formula, pares):
    """Valor de verdade de `formula` com as variáveis substituídas por constantes.
    pares: lista de (variável, constante) na biblioteca indicada."""
    if biblioteca == "z3":
        return z3.is_true(z3.simplify(z3.substitute(formula, *pares)))
    return formula.substitute(dict(pares)).simplify().is_true()


@app.function
def pares_estados(ops, x, x1, antes, depois):
    """Substituições que fixam os estados x e x1 nos valores concretos antes e depois."""
    c = ops["const"]
    return ([(x[v], c(a)) for v, a in zip("nrst", antes)]
            + [(x1[v], c(d)) for v, d in zip("nrst", depois)])


@app.function
def diagrama_mermaid(vista):
    """Texto do diagrama dentro de um mo.mermaid."""
    bruto = re.search(r"data-diagram='([^']*)'", vista.text).group(1)
    return json.loads(html.unescape(bruto))


@app.class_definition
class TestGenerico(unittest.TestCase):
    def test_valido_tautologia(self):
        x = z3.Int("x")
        self.assertEqual(valido(x + 0 == x), (True, None))

    def test_valido_contraexemplo(self):
        x = z3.Int("x")
        ok, modelo = valido(x > 5)
        self.assertFalse(ok)
        self.assertLessEqual(modelo.eval(x).as_long(), 5)

    def _ts0(self, bad):
        x, x1 = z3.Int("x"), z3.Int("x'")
        chc, inv = vc_gen([z3.IntSort()], x <= 0, z3.And(x < 5, x1 == x + 1), bad(x), [x], [x1])
        return x, chc, inv

    def test_solve_horn_ts0_seguro(self):
        x, chc, inv = self._ts0(lambda x: x >= 10)
        res, modelo, tempo = solve_horn(chc)
        self.assertEqual(res, z3.sat)
        self.assertGreaterEqual(tempo, 0)
        self.assertTrue(valido(z3.Implies(modelo.eval(inv), x < 10))[0])

    def test_solve_horn_ts0_inseguro(self):
        _, chc, _ = self._ts0(lambda x: x >= 4)
        res, modelo, _ = solve_horn(chc)
        self.assertEqual(res, z3.unsat)
        self.assertIsNone(modelo)

    def test_solve_horn_max_unfold(self):
        x, x1 = z3.Int("x"), z3.Int("x'")
        chc, _ = vc_gen([z3.IntSort()], x == 0, z3.And(x < 100, x1 == x + 1), x >= 40, [x], [x1])
        self.assertEqual(solve_horn(chc, max_unfold=10)[0], z3.unknown)
        self.assertEqual(solve_horn(chc, max_unfold=0)[0], z3.unsat)

    def test_vc_gen_tres_clausulas(self):
        a, b, a1, b1 = z3.Ints("a b a' b'")
        chc, inv = vc_gen([z3.IntSort()] * 2, a == 0, z3.And(a1 == a, b1 == b), b < 0,
                          [a, b], [a1, b1])
        self.assertEqual(len(chc), 3)
        self.assertTrue(all(z3.is_quantifier(c) and c.is_forall() for c in chc))
        self.assertEqual(inv.decl().arity(), 2)

    def test_iterar_transformador_comprimento(self):
        inicial = Bool(False)
        lista = iterar_transformador(lambda p: p, inicial, 5)
        self.assertEqual(len(lista), 6)
        self.assertIs(lista[0], inicial)

    def test_iterar_transformador_ficha11(self):
        from pysmt.shortcuts import GT, Equals, Not, Or, Solver, Symbol
        from pysmt.typing import INT
        x = Symbol("x_teste_ficha11", INT)

        def passo(wp):
            return Or(Equals(x, Int(2)),
                      PAnd(GT(x, Int(0)), Not(Equals(x, Int(2))), wp.substitute({x: x - Int(5)})))

        wp = iterar_transformador(passo, Equals(x, Int(2)), 10)[-1]
        for val, inseguro in ((5, False), (17, True)):
            with Solver(name="z3") as s:
                s.add_assertion(wp.substitute({x: Int(val)}))
                self.assertEqual(s.solve(), inseguro, f"x = {val}")

    def test_chc_para_texto(self):
        chc, _ = chc_pre("int", 4, 9)
        texto = chc_para_texto(chc)
        self.assertEqual(texto.count("ForAll"), len(chc))
        self.assertEqual(len(texto.split("\n\n")), len(chc))

    def test_tabela(self):
        self.assertNotIsInstance(tabela([]), mo.ui.table)
        t = tabela([{"r": z3.sat, "c": (1, 2), "k": 3}], colunas=["k", "r", "c", "x"])
        self.assertEqual(t.data, [{"k": 3, "r": "sat", "c": "(1, 2)", "x": None}])


@app.class_definition
class TestSimulador(unittest.TestCase):
    def test_raiz_correta(self):
        for w in range(2, 11, 2):
            for n in range(2 ** w):
                res = executar_concreto(n, w)
                if res[0] == "stop":
                    self.assertEqual(res[1], math.isqrt(n), f"w = {w}, n = {n}")
                    self.assertEqual(res[2], res[1], f"w = {w}, n = {n}")

    def test_erro_e_overflow(self):
        for w in range(2, 11, 2):
            primeiro = menor_input_com_erro(w)
            for n in range(2 ** w):
                res = executar_concreto(n, w)
                self.assertEqual(res[0] == "error", n >= primeiro, f"w = {w}, n = {n}")
                if res[0] == "error":
                    _, _, s, t = res[1]
                    self.assertGreaterEqual(s + t, 2 ** w)


@app.class_definition
class TestModelo(unittest.TestCase):
    def test_comparacoes_sem_sinal(self):
        ops = ops_dominio("z3", "bv", 8)
        c = ops["const"]
        self.assertFalse(z3.is_true(z3.simplify(ops["le"](c(200), c(1)))))
        self.assertTrue(z3.is_true(z3.simplify(ops["lt"](c(1), c(200)))))

    def test_overflow_na_fronteira(self):
        w = 4
        M = 2 ** w
        for bib in ("z3", "pysmt"):
            for dom in ("bv", "int"):
                ops = ops_dominio(bib, dom, w)
                c = ops["const"]
                with self.subTest(biblioteca=bib, dominio=dom):
                    self.assertTrue(avaliar(bib, ops["overflow"](c(M - 1), c(1)), []))
                    self.assertFalse(avaliar(bib, ops["overflow"](c(M - 2), c(1)), []))

    def test_input_com_b_grande(self):
        w = 4
        for bib in ("z3", "pysmt"):
            for dom in ("bv", "int"):
                ops = ops_dominio(bib, dom, w)
                n = declarar_estado(bib, dom, w)["n"]
                for b in (2 ** w, 2 ** w + 5):
                    with self.subTest(biblioteca=bib, dominio=dom, b=b):
                        f = ops["input"](n, b)  # não pode lançar exceção
                        for v in (0, 2 ** w - 1):
                            self.assertTrue(avaliar(bib, f, [(n, ops["const"](v))]))

    def test_combinacao_invalida(self):
        with self.assertRaises(ValueError):
            ops_dominio("z3", "real", 4)

    def test_declarar_estado(self):
        for bib in ("z3", "pysmt"):
            self.assertEqual(list(declarar_estado(bib, "bv", 6)), ["n", "r", "s", "t"])
        declarar_estado("pysmt", "int", 6)
        declarar_estado("pysmt", "bv", 6)  # não pode dar PysmtTypeError
        x, x1 = declarar_estado("z3", "bv", 6), declarar_estado("z3", "bv", 6, "'")
        self.assertFalse(x["n"].eq(x1["n"]))

    def test_transicoes_arestas(self):
        ops = ops_dominio("z3", "bv", 4)
        T = transicoes(ops, declarar_estado("z3", "bv", 4), declarar_estado("z3", "bv", 4, "'"), 9)
        self.assertEqual(set(T), ARESTAS)

    def test_transicoes_vs_simulador(self):
        w = 4
        for bib in ("z3", "pysmt"):
            for dom in ("bv", "int"):
                ops = ops_dominio(bib, dom, w)
                x, x1 = declarar_estado(bib, dom, w), declarar_estado(bib, dom, w, "'")
                for b in (9, 10, 16):
                    T = transicoes(ops, x, x1, b)
                    for n in range(min(b, 2 ** w)):
                        traco = traco_concreto(n, w)
                        for (origem, antes), (destino, depois) in zip(traco, traco[1:]):
                            pares = pares_estados(ops, x, x1, antes, depois)
                            with self.subTest(biblioteca=bib, dominio=dom, b=b, n=n,
                                              aresta=(origem, destino)):
                                self.assertTrue(avaliar(bib, T[(origem, destino)], pares))
                                for (o, d), f in T.items():
                                    if o == origem and d != destino:
                                        self.assertFalse(avaliar(bib, f, pares))
                    # um input fora do intervalo é rejeitado
                    if b < 2 ** w:
                        pares = pares_estados(ops, x, x1, (b, 0, 0, 0), (b, 0, 1, 1))
                        self.assertFalse(avaliar(bib, T[("system", "loop")], pares))

    def test_desenhar_cfa_arestas(self):
        texto = diagrama_mermaid(desenhar_cfa())
        arestas = set(re.findall(r"(\w+)\s*-->\|[^|]*\|\s*(\w+)", texto))
        self.assertEqual(arestas, ARESTAS)


@app.class_definition
class TestWp(unittest.TestCase):
    def test_um_desdobramento(self):
        w = 4
        ops = ops_dominio("pysmt", "bv", w)
        x = declarar_estado("pysmt", "bv", w)
        n, s, t = x["n"], x["s"], x["t"]
        seguranca = transformador_loop(Bool(True), Bool(False), w)(Bool(False))
        esperado = PAnd(ops["le"](s, n), ops["overflow"](s, ops["soma"](t, ops["const"](2))))
        self.assertTrue(is_valid(Iff(seguranca, esperado)))
        terminacao = transformador_loop(Bool(False), Bool(True), w)(Bool(False))
        self.assertTrue(is_valid(Iff(terminacao, ops["lt"](n, s))))

    def test_detetar_inseguro_vs_simulador(self):
        w = 4
        for dom in ("bv", "int"):
            for b in range(1, 2 ** w + 1):
                d = detetar_inseguro(w, b, k_max=2 ** w, dominio=dom)  # 2^w iterações chegam sempre
                com_erro = [n for n in range(b) if executar_concreto(n, w)[0] == "error"]
                with self.subTest(dominio=dom, b=b):
                    self.assertEqual(d["inseguro"], bool(com_erro))
                    if com_erro:
                        self.assertEqual(executar_concreto(d["n"], w)[0], "error")
                        self.assertEqual(d["k"], min(executar_concreto(n, w)[2] for n in com_erro))

    def test_system_k(self):
        from pysmt.shortcuts import Solver
        w = 4
        for b, satisfazivel in ((b_maximo(w), False), (b_maximo(w) + 1, True)):
            with Solver(name="z3") as s:
                s.add_assertion(system_k(2 ** w, b, Bool(True), Bool(False), w))
                self.assertEqual(s.solve(), satisfazivel, f"b = {b}")


@app.class_definition
class TestCHC(unittest.TestCase):
    def test_pos_condicao_exata(self):
        casos = [(4, "bv", range(16)), (4, "int", range(16)), (6, "bv", range(64)),
                 (8, "bv", (14, 15, 16, 17, 200, 255))]  # r grande: r^2 dá a volta em w bits
        for w, dom, valores_r in casos:
            ops = ops_dominio("z3", dom, w)
            x = declarar_estado("z3", dom, w)
            f = pos_condicao(dom, w, x)
            for n in range(2 ** w):
                for r in valores_r:
                    pares = [(x["n"], ops["const"](n)), (x["r"], ops["const"](r))]
                    with self.subTest(w=w, dominio=dom, n=n, r=r):
                        self.assertEqual(avaliar("z3", f, pares), r == math.isqrt(n))

    def test_numero_de_clausulas(self):
        self.assertEqual(len(chc_pre("bv", 4, 9)[0]), 5)
        self.assertEqual(len(chc_pos("bv", 4, 9)[0]), 5)
        self.assertEqual(len(chc_pos("bv", 4, 9, com_assert=True)[0]), 6)

    def test_pre_pos_vs_forca_bruta(self):
        w = 4
        primeiro = menor_input_com_erro(w)
        for dom in ("bv", "int"):
            for b in range(1, 2 ** w + 1):
                esperado = z3.unsat if primeiro < b else z3.sat
                for gerador in (chc_pre, chc_pos):
                    with self.subTest(dominio=dom, b=b, sistema=gerador.__name__):
                        self.assertEqual(solve_horn(gerador(dom, w, b)[0])[0], esperado)

    def test_correr_spacer(self):
        w = 4
        chaves = {"sistema", "domínio", "w", "B", "resultado", "leitura", "tempo (s)",
                  "invariante", "max_unfold"}
        seguro = correr_spacer("pre", "int", w, b_maximo(w))
        inseguro = correr_spacer("pos", "int", w, b_maximo(w) + 1)
        self.assertEqual(set(seguro), chaves)
        self.assertEqual((seguro["resultado"], seguro["leitura"]), ("sat", "seguro"))
        self.assertIsInstance(seguro["invariante"], str)
        self.assertEqual((inseguro["resultado"], inseguro["leitura"]), ("unsat", "inseguro"))
        self.assertIsNone(inseguro["invariante"])
        with self.assertRaises(ValueError):
            correr_spacer("xyz", "int", w, 9)

    def test_experiencias_spacer_poda(self):
        chamadas = []

        def falso(sistema, dominio, w, b, **kwargs):
            chamadas.append((sistema, dominio, w, b))
            res = "unknown" if (dominio, sistema) == ("bv", "pos") and w >= 4 else "sat"
            return {"sistema": sistema, "domínio": dominio, "w": w, "B": b, "resultado": res,
                    "leitura": "x", "tempo (s)": 0.0, "invariante": None, "max_unfold": 0}

        with mock.patch.object(rq, "correr_spacer", falso):
            linhas = experiencias_spacer((2, 4, 6), ("bv",), ("pre", "pos"))
        self.assertEqual(len(linhas), 3 * 1 * 2 * 2)
        self.assertIn(("pos", "bv", 4, b_maximo(4) + 1), chamadas)  # B+1 do mesmo w corre
        self.assertNotIn(6, [w for s, d, w, b in chamadas if s == "pos"])
        podadas = [l for l in linhas if l["w"] == 6 and l["sistema"] == "pos"]
        self.assertEqual(len(podadas), 2)
        self.assertTrue(all("não testado" in l["leitura"] for l in podadas))


@app.class_definition
class TestB(unittest.TestCase):
    def test_b_vs_forca_bruta(self):
        for w in range(2, 15, 2):
            self.assertEqual(b_maximo(w), menor_input_com_erro(w), f"w = {w}")

    def test_seguro_com_b(self):
        for w in (2, 4, 8, 16):
            for dom in ("bv", "int"):
                with self.subTest(w=w, dominio=dom):
                    condicoes = provar_seguro(w, b_maximo(w), dom)
                    self.assertEqual(len(condicoes), 4)
                    self.assertTrue(all(v is True for v in condicoes.values()), condicoes)

    def test_b_mais_1_nao_fecha(self):
        for w in (4, 8):
            for dom in ("bv", "int"):
                with self.subTest(w=w, dominio=dom):
                    self.assertIs(provar_seguro(w, b_maximo(w) + 1, dom)["safety"], False)

    def test_para_todo_w(self):
        condicoes = provar_seguro_para_todo_w()
        self.assertEqual(len(condicoes), 4)
        self.assertTrue(all(v is True for v in condicoes.values()), condicoes)

    def test_inseguro_com_b_mais_1(self):
        for w in range(2, 11, 2):
            b = b_maximo(w) + 1
            p = provar_inseguro(w, b)
            with self.subTest(w=w):
                self.assertIs(p["inseguro"], True)
                self.assertLess(p["n"], b)
                self.assertEqual(p["traço"][0][0], "system")
                self.assertEqual(p["traço"][-1][0], "error")
                self.assertEqual(executar_concreto(p["n"], w)[0], "error")

    def test_inseguro_com_b(self):
        for w in (2, 4, 6):
            p = provar_inseguro(w, b_maximo(w), k_max=2 ** w)  # 2^w iterações chegam sempre
            self.assertIsNone(p["inseguro"], f"w = {w}")

    def test_k_max(self):
        w = 14
        b = b_maximo(w) + 1
        self.assertIsNone(provar_inseguro(w, b)["inseguro"])  # K_MAX não chega
        iteracoes = executar_concreto(b_maximo(w), w)[2]
        self.assertIs(provar_inseguro(w, b, k_max=iteracoes)["inseguro"], True)

    def test_assert(self):
        for w in (4, 8):
            for dom in ("bv", "int"):
                self.assertIs(verificar_assert(w, b_maximo(w), dom), True, f"w = {w}, {dom}")


@app.class_definition
class TestTerminacao(unittest.TestCase):
    def test_ranking_decresce_concreto(self):
        w = 6
        for dom in ("bv", "int"):
            ops = ops_dominio("z3", dom, w)
            x = declarar_estado("z3", dom, w)
            V = funcao_ranking(ops, x)

            def valor(estado):
                pares = [(x[v], ops["const"](a)) for v, a in zip("nrst", estado)]
                v = z3.simplify(z3.substitute(V, *pares))
                return v.as_long()  # sem sinal em BitVec

            for n in range(b_maximo(w)):
                cabecas = [e for local, e in traco_concreto(n, w) if local == "loop"]
                for antes, depois in zip(cabecas, cabecas[1:]):
                    with self.subTest(dominio=dom, n=n, estado=antes):
                        self.assertGreaterEqual(valor(antes), 0)
                        self.assertLess(valor(depois), valor(antes))  # inclui a última, que sai

    def test_chc_ranking(self):
        for w in (4, 8, 16):
            for dom in ("bv", "int"):
                for b in (b_maximo(w), 2 ** w):
                    with self.subTest(w=w, dominio=dom, b=b):
                        self.assertEqual(solve_horn(chc_ranking(dom, w, b)[0])[0], z3.sat)

    def test_chc_ranking_errada(self):
        errada = lambda ops, x: x["s"]  # cresce em cada iteração
        for dom in ("bv", "int"):
            self.assertEqual(solve_horn(chc_ranking(dom, 8, b_maximo(8), errada)[0])[0],
                             z3.unsat, dom)

    def test_lookahead_minimo(self):
        for w in range(2, 11, 2):
            b = b_maximo(w)
            esperado = max(executar_concreto(n, w)[2] for n in range(b)) + 1
            self.assertEqual(lookahead_minimo(w, b), esperado, f"w = {w}")

    def test_lookahead_insuficiente(self):
        for w in (4, 6, 8):
            b = b_maximo(w)
            k = lookahead_minimo(w, b)
            self.assertTrue(termina_lookahead(w, k, b)[0])
            ok, n, _ = termina_lookahead(w, k - 1, b)
            with self.subTest(w=w):
                self.assertFalse(ok)
                self.assertLess(n, b)
                self.assertEqual(executar_concreto(n, w)[2], k - 1)

    def test_lookahead_com_erro(self):
        w = 6
        self.assertTrue(termina_lookahead(w, K_MAX, 2 ** w, erro_termina=True)[0])
        self.assertFalse(termina_lookahead(w, K_MAX, 2 ** w, erro_termina=False)[0])


@app.class_definition
class TestResultados(unittest.TestCase):
    def _entradas(self):
        wp = [{"B": b_maximo(8), "inseguro": False, "k": None, "n": None}]
        spacer = [{"caso": "B", "sistema": "pre", "domínio": "bv", "w": 4, "B": 9,
                   "resultado": "sat", "leitura": "seguro", "tempo (s)": 0.1,
                   "invariante": "x", "max_unfold": 0}]
        maior_b = [{"w": 4, "menor n com erro": 9, "B(w)": 9, "seguro com B": True,
                    "inseguro com B+1": True}]
        term = [{"w": 4, "domínio": "bv", "técnica": "ranking (CHC)", "resultado": "sat",
                 "tempo (s)": 0.1}]
        return wp, spacer, maior_b, term

    def test_tudo_none(self):
        self.assertEqual(resumir_resultados(None, None, None, None), [])

    def test_formato(self):
        entradas = self._entradas()
        copias = copy.deepcopy(entradas)
        linhas = resumir_resultados(*entradas)
        self.assertEqual(len(linhas), 4)
        self.assertEqual(len({tuple(l) for l in linhas}), 1)  # mesmas chaves, mesma ordem
        self.assertIn("confere", linhas[0])
        self.assertTrue(all(l["confere"] == "✓" for l in linhas), linhas)
        self.assertEqual(entradas, copias)  # não altera as entradas

    def test_deteta_resultado_errado(self):
        _, spacer, maior_b, _ = self._entradas()
        errado = dict(spacer[0], leitura="inseguro", resultado="unsat")
        inconclusivo = dict(spacer[0], leitura="inconclusivo", resultado="unknown")
        linhas = resumir_resultados(None, [errado, inconclusivo], None, None)
        self.assertEqual([l["confere"] for l in linhas], ["✗", "—"])

    def test_maior_b(self):
        _, _, maior_b, _ = self._entradas()
        casos = [
            ({}, "✓"),
            ({"B(w)": 10}, "✗"),                        # fórmula diferente da força bruta
            ({"seguro com B": False}, "✗"),              # prova contrária ao esperado
            ({"inseguro com B+1": None}, "—"),          # prova inconclusiva
            # a comparação com a força bruta não usa o solver: um erro nela é certo,
            # mesmo quando uma das provas não responde
            ({"B(w)": 10, "seguro com B": None}, "✗"),
        ]
        for alteracao, esperado in casos:
            with self.subTest(**{k.replace(" ", "_").replace("(", "").replace(")", ""): v
                                 for k, v in alteracao.items()}):
                linha = resumir_resultados(None, None, [dict(maior_b[0], **alteracao)], None)[0]
                self.assertEqual(linha["confere"], esperado)


@app.cell
def _():
    _classes = [TestGenerico, TestSimulador, TestModelo, TestWp, TestCHC, TestB,
                TestTerminacao, TestResultados]
    _suite = unittest.TestSuite(
        unittest.defaultTestLoader.loadTestsFromTestCase(_c) for _c in _classes
    )
    _saida = io.StringIO()
    _inicio = time.perf_counter()
    _res = unittest.TextTestRunner(stream=_saida, verbosity=2).run(_suite)
    mo.vstack([
        mo.md(
            f"**{_res.testsRun} testes** em {time.perf_counter() - _inicio:.0f} s — "
            f"{len(_res.failures)} falhas, {len(_res.errors)} erros, "
            f"{len(_res.skipped)} ignorados"
        ),
        mo.plain_text(_saida.getvalue()),
    ])
    return


if __name__ == "__main__":
    app.run()