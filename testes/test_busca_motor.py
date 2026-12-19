"""Motor de busca: tokens, plural, sinônimos e filtro por tipo. Sem rede."""
import json
import subprocess
import unittest

from testes.apoio import RAIZ


def _rodar(script):
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(proc.stderr or proc.stdout or "node falhou")
    return json.loads(proc.stdout)


def _pagamentos_reais():
    pag = json.loads((RAIZ / "data" / "pag.json").read_text(encoding="utf-8"))
    campos = pag["fields"]
    dics = pag["dicts"]
    buckets = ["fornecedor", "folha", "iprev", "extra"]
    saida = []
    for row in pag["rows"]:
        o = {}
        for k, v in zip(campos, row):
            o[k] = dics[k][v] if k in dics and k not in ("id", "data") else v
        o["bucket"] = buckets[row[campos.index("bucket")]]
        o["area"] = dics["area"][row[campos.index("areaSlug")]]
        saida.append(o)
    return saida


class BuscaMotor(unittest.TestCase):
    def test_plural_simples(self):
        r = _rodar(
            """
            import { singular } from './assets/busca.js';
            console.log(JSON.stringify({
              salarios: singular('salarios'),
              medicamentos: singular('medicamentos'),
              obras: singular('obras'),
              servidores: singular('servidores'),
            }));
            """
        )
        self.assertEqual(r["salarios"], "salario")
        self.assertEqual(r["medicamentos"], "medicamento")
        self.assertEqual(r["obras"], "obra")
        self.assertEqual(r["servidores"], "servidor")

    def test_consultas_reais_folha(self):
        pags = _pagamentos_reais()
        entrada = RAIZ / "testes" / "_busca_pags.json"
        try:
            entrada.write_text(json.dumps(pags), encoding="utf-8")
            r = _rodar(
                """
                import { indexar, orcamentarios, buscarLista } from './assets/busca.js';
                import { readFileSync } from 'fs';
                const pags = JSON.parse(readFileSync('testes/_busca_pags.json', 'utf8'));
                const R0 = indexar(orcamentarios(pags));
                const folhaSal = buscarLista(R0, { consulta: 'Folha Salarial', tipo: 'todos' });
                const salarios = buscarLista(R0, { consulta: 'Salários', tipo: 'todos' });
                const salario = buscarLista(R0, { consulta: 'salário', tipo: 'todos' });
                const fora = buscarLista(R0, { consulta: 'salarial pessoal', tipo: 'todos' });
                const empresas = buscarLista(R0, { consulta: 'Folha Salarial', tipo: 'empresas' });
                const soFolha = buscarLista(R0, { consulta: 'Folha Salarial', tipo: 'folha' });
                const merenda = buscarLista(R0, { consulta: 'merenda', tipo: 'todos' });
                const vazio = buscarLista(R0, { consulta: 'xyzzyqqqnaoexiste', tipo: 'todos' });
                const extra = buscarLista(pags.map(p => ({...p})), { consulta: 'folha', tipo: 'todos' });
                const papel = folhaSal.filter(p => /papel higien|folha dupla|toalha de papel/i.test((p.desc||'')+' '+(p._t||'')));
                const celular = folhaSal.filter(p => /telefonia movel pessoal/i.test(p._t||''));
                console.log(JSON.stringify({
                  nFolhaSal: folhaSal.length,
                  brutoFolhaSal: folhaSal.reduce((s,p)=>s+p.bruto,0),
                  nSalarios: salarios.length,
                  nSalario: salario.length,
                  nFora: fora.length,
                  nEmpresas: empresas.length,
                  nSoFolha: soFolha.length,
                  bucketsFolha: [...new Set(soFolha.map(p => p.bucket))],
                  bucketsEmp: [...new Set(empresas.map(p => p.bucket))],
                  nMerenda: merenda.length,
                  nVazio: vazio.length,
                  extraNoTodos: extra.filter(p => p.bucket === 'extra').length,
                  nPapel: papel.length,
                  nCelular: celular.length,
                  orc: R0.length,
                }));
                """
            )
        finally:
            if entrada.exists():
                entrada.unlink()
        self.assertGreater(r["nFolhaSal"], 100, r)
        self.assertGreater(r["nSalarios"], 100, r)
        self.assertGreater(r["nSalario"], 100, r)
        self.assertGreater(r["nFora"], 0, r)
        self.assertEqual(r["nVazio"], 0)
        self.assertGreater(r["nMerenda"], 0)
        self.assertEqual(r["extraNoTodos"], 0)
        self.assertTrue(set(r["bucketsFolha"]) <= {"folha", "iprev"}, r)
        self.assertEqual(r["bucketsEmp"], ["fornecedor"] if r["nEmpresas"] else [])
        self.assertGreater(r["nSoFolha"], r["nEmpresas"])
        self.assertEqual(r["nPapel"], 0, r)
        self.assertEqual(r["nCelular"], 0, r)

    def test_sinonimo_e_indice_fixture(self):
        r = _rodar(
            """
            import { indexar, casaConsulta, textoBusca, buscarLista } from './assets/busca.js';
            const pags = indexar([
              { id: 1, desc: 'FOLHA DE PAGAMENTO', fav: 'MUNICIPIO', docId: '1', acao: 'CUSTEIO DE PESSOAL ATIVO', prog: '', nat: '3.1.90.11.00 — VENCIMENTOS E VANTAGENS FIXAS - PESSOAL CIVIL', area: 'Administração', sub: 'ADMINISTRAÇÃO GERAL', bucket: 'folha', bruto: 100 },
              { id: 2, desc: 'AQUISICAO DE MEDICAMENTOS', fav: 'FARMA LTDA', docId: '2', acao: '', prog: '', nat: 'MATERIAL', area: 'Saúde', sub: 'ATENÇÃO BÁSICA', bucket: 'fornecedor', bruto: 50 },
              { id: 3, desc: 'COLETA DE RESIDUOS SOLIDOS', fav: 'LIMPA', docId: '3', acao: '', prog: '', nat: '', area: 'Urbanismo', sub: 'SERVIÇOS URBANOS', bucket: 'fornecedor', bruto: 40 },
              { id: 4, desc: 'RESTOS A PAGAR', fav: 'X', docId: '4', acao: '', prog: '', nat: '', area: '', sub: '', bucket: 'extra', bruto: 10 },
            ]);
            console.log(JSON.stringify({
              salario: casaConsulta(pags[0]._t, 'Salários'),
              remedio: casaConsulta(pags[1]._t, 'remédio'),
              lixo: casaConsulta(pags[2]._t, 'lixo'),
              ordem: casaConsulta(textoBusca({ desc: 'pagamento da folha mensal', nat: 'pessoal civil' }), 'pessoal folha'),
              extra: buscarLista(pags, { consulta: 'folha', tipo: 'todos' }).some(p => p.bucket === 'extra'),
            }));
            """
        )
        self.assertTrue(r["salario"])
        self.assertTrue(r["remedio"])
        self.assertTrue(r["lixo"])
        self.assertTrue(r["ordem"])
        self.assertFalse(r["extra"])

    def test_damerau_troca_letras_vizinhas(self):
        r = _rodar(
            """
            import { damerau } from './assets/busca.js';
            console.log(JSON.stringify({
              salraio: damerau('salraio', 'salario'),
              asfato: damerau('asfato', 'asfalto'),
              remedo: damerau('remedo', 'remedio'),
              hospitl: damerau('hospitl', 'hospital'),
              mernda: damerau('mernda', 'merenda'),
              igual: damerau('saude', 'saude'),
            }));
            """
        )
        self.assertEqual(r["salraio"], 1)
        self.assertEqual(r["asfato"], 1)
        self.assertEqual(r["remedo"], 1)
        self.assertEqual(r["hospitl"], 1)
        self.assertEqual(r["mernda"], 1)
        self.assertEqual(r["igual"], 0)

    def test_erros_prefixos_genericos_e_falsos_positivos(self):
        pags = _pagamentos_reais()
        entrada = RAIZ / "testes" / "_busca_pags.json"
        try:
            entrada.write_text(json.dumps(pags), encoding="utf-8")
            r = _rodar(
                """
                import { indexar, orcamentarios, buscarLista, avisoDaBusca } from './assets/busca.js';
                import { readFileSync } from 'fs';
                const pags = JSON.parse(readFileSync('testes/_busca_pags.json', 'utf8'));
                const R0 = indexar(orcamentarios(pags));
                const n = (q) => buscarLista(R0, { consulta: q, tipo: 'todos' }).length;
                const amostra = (q, k=8) => buscarLista(R0, { consulta: q, tipo: 'todos' }).slice(0, k).map(p => (p._t || ''));
                const papelSalario = buscarLista(R0, { consulta: 'salario', tipo: 'todos' })
                  .filter(p => /papel higien|folha dupla|toalha de papel|folha de papel/i.test((p.desc||'')+' '+(p._t||'')));
                const folhaPapel = buscarLista(R0, { consulta: 'folha de papel', tipo: 'todos' });
                const luz = buscarLista(R0, { consulta: 'luz', tipo: 'todos' });
                const luzRuim = luz.filter(p => /escola luz|helio luz|som e luz|brinquedo.*luz/.test(p._t||''));
                const guarda = buscarLista(R0, { consulta: 'guarda', tipo: 'todos' });
                const guardaRuim = guarda.filter(p => /guarda vida|guarda de documentos|guarda corpo/.test(p._t||''));
                const computador = buscarLista(R0, { consulta: 'computador', tipo: 'todos' });
                const tomografo = computador.filter(p => /tomografo computadorizado|tomografia computadorizada/.test(p._t||''));
                const natal = buscarLista(R0, { consulta: 'natal', tipo: 'todos' });
                const natalia = natal.filter(p => /natalia|nataly/.test(p._t||''));
                console.log(JSON.stringify({
                  asfato: n('asfato'),
                  remedo: n('remedo'),
                  salrio: n('salrio'),
                  hospitl: n('hospitl'),
                  mernda: n('mernda'),
                  salraio: n('salraio'),
                  educa: n('educa'),
                  paviment: n('paviment'),
                  medica: n('medica'),
                  posto: n('posto de saude'),
                  show: n('show'),
                  onibus: n('onibus'),
                  guarda: n('guarda'),
                  uniforme: n('uniforme'),
                  internet: n('internet'),
                  asfalto: n('asfalto'),
                  remedio: n('remedio'),
                  salario: n('salario'),
                  avisoAsfato: avisoDaBusca(R0, 'asfato'),
                  avisoRemedio: avisoDaBusca(R0, 'remedio'),
                  avisoEduca: avisoDaBusca(R0, 'educa'),
                  nPapelSalario: papelSalario.length,
                  nFolhaPapel: folhaPapel.length,
                  folhaPapelSalario: folhaPapel.filter(p => p.bucket === 'folha' || p.bucket === 'iprev').length,
                  nLuz: luz.length,
                  nLuzRuim: luzRuim.length,
                  nGuardaRuim: guardaRuim.length,
                  nTomografo: tomografo.length,
                  nNatalia: natalia.length,
                  nInexistente: n('xyzzyqqqnaoexiste'),
                  nCurtoFuzzy: n('ubsx'),
                  amostraEduca: amostra('educa', 3),
                  amostraPaviment: amostra('paviment', 3),
                }));
                """
            )
        finally:
            if entrada.exists():
                entrada.unlink()
        self.assertGreater(r["asfato"], 0, r)
        self.assertEqual(r["asfato"], r["asfalto"], r)
        self.assertGreater(r["remedo"], 0, r)
        self.assertEqual(r["remedo"], r["remedio"], r)
        self.assertGreater(r["salrio"], 100, r)
        self.assertEqual(r["salrio"], r["salario"], r)
        self.assertGreater(r["hospitl"], 0, r)
        self.assertGreater(r["mernda"], 0, r)
        self.assertEqual(r["salraio"], r["salario"], r)
        self.assertGreater(r["educa"], 100, r)
        self.assertGreater(r["paviment"], 0, r)
        self.assertGreater(r["medica"], 0, r)
        self.assertGreater(r["posto"], 0, r)
        self.assertGreater(r["show"], 0, r)
        self.assertGreater(r["onibus"], 0, r)
        self.assertGreater(r["guarda"], 0, r)
        self.assertGreater(r["uniforme"], 0, r)
        self.assertGreater(r["internet"], 0, r)
        self.assertIn("aproximação", r["avisoAsfato"])
        self.assertIn("asfalto", r["avisoAsfato"])
        self.assertIn("remedio", r["avisoRemedio"])
        self.assertEqual(r["avisoEduca"], "")
        self.assertEqual(r["nPapelSalario"], 0, r)
        self.assertEqual(r["folhaPapelSalario"], 0, r)
        self.assertGreater(r["nLuz"], 0, r)
        self.assertEqual(r["nLuzRuim"], 0, r)
        self.assertEqual(r["nGuardaRuim"], 0, r)
        self.assertEqual(r["nTomografo"], 0, r)
        self.assertEqual(r["nNatalia"], 0, r)
        self.assertEqual(r["nInexistente"], 0, r)
        self.assertEqual(r["nCurtoFuzzy"], 0, r)
        self.assertTrue(any("educacao" in t or "educacao" in t.replace("ç", "c") for t in r["amostraEduca"]) or r["educa"] > 0)

    def test_benchmark_busca_base_real(self):
        pags = _pagamentos_reais()
        entrada = RAIZ / "testes" / "_busca_pags.json"
        try:
            entrada.write_text(json.dumps(pags), encoding="utf-8")
            r = _rodar(
                """
                import { indexar, orcamentarios, buscarLista } from './assets/busca.js';
                import { readFileSync } from 'fs';
                const pags = JSON.parse(readFileSync('testes/_busca_pags.json', 'utf8'));
                const R0 = indexar(orcamentarios(pags));
                buscarLista(R0, { consulta: 'merenda', tipo: 'todos' });
                const consultas = ['salario', 'asfato', 'posto de saude', 'educa', 'onibus', 'remedo', 'hospitl', 'luz'];
                const tempos = {};
                for (const q of consultas) {
                  const amostras = [];
                  for (let i = 0; i < 5; i++) {
                    const t0 = performance.now();
                    buscarLista(R0, { consulta: q, tipo: 'todos' });
                    amostras.push(performance.now() - t0);
                  }
                  amostras.sort((a, b) => a - b);
                  tempos[q] = amostras[2];
                }
                console.log(JSON.stringify({ n: pags.length, orc: R0.length, tempos }));
                """
            )
        finally:
            if entrada.exists():
                entrada.unlink()
        self.assertGreaterEqual(r["n"], 28000, r)
        for q, ms in r["tempos"].items():
            self.assertLess(ms, 50, f"{q} levou {ms:.1f} ms (limite 50 ms): {r}")
