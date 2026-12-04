const cadastro = document.querySelector('#cadastro');
const retirada = document.querySelector('#retirada');
const filtro = document.querySelector('#filtro');
const aviso = document.querySelector('#aviso');
const historico = document.querySelector('#historico');
const inventario = document.querySelector('#inventario');
const seletorEquipamento = retirada.elements.equipamento;

const situacoes = {
  em_aberto: 'No prazo',
  atrasado: 'Atrasado',
  devolvido: 'Devolvido',
};

let equipamentos = [];
let emprestimos = [];

async function requisitar(url, metodo = 'GET', dados) {
  const opcoes = { method: metodo };
  if (dados) {
    opcoes.headers = { 'Content-Type': 'application/json' };
    opcoes.body = JSON.stringify(dados);
  }
  const resposta = await fetch(url, opcoes);
  const resultado = await resposta.json();
  if (!resposta.ok) {
    const erro = typeof resultado.detail === 'string'
      ? resultado.detail
      : 'Confira os dados preenchidos.';
    throw new Error(erro);
  }
  return resultado;
}

function avisar(texto, erro = false) {
  aviso.textContent = texto;
  aviso.classList.toggle('erro', erro);
}

function formatarPrazo(iso) {
  return iso.split('-').reverse().join('/');
}

function atualizarHistorico() {
  const selecionados = emprestimos.filter(item => !filtro.value || item.status === filtro.value);
  historico.replaceChildren();
  document.querySelector('#historico-vazio').hidden = selecionados.length > 0;

  for (const item of selecionados) {
    const linha = historico.insertRow();
    const valores = [
      `${item.equipamento} · ${item.patrimonio}`,
      item.responsavel,
      new Date(item.retirada_em).toLocaleDateString('pt-BR'),
      formatarPrazo(item.prazo),
    ];
    for (const valor of valores) linha.insertCell().textContent = valor;

    const status = linha.insertCell();
    status.textContent = situacoes[item.status];
    status.className = `situacao ${item.status}`;
    const acao = linha.insertCell();
    if (item.devolvido_em) {
      acao.textContent = new Date(item.devolvido_em).toLocaleDateString('pt-BR');
      continue;
    }

    const botao = document.createElement('button');
    botao.type = 'button';
    botao.textContent = 'Devolver';
    botao.setAttribute('aria-label', `Devolver ${item.equipamento} (${item.patrimonio})`);
    botao.addEventListener('click', () => executar(
      botao,
      () => requisitar(`/api/emprestimos/${item.id}/devolucao`, 'PATCH'),
      'Devolução registrada.',
    ));
    acao.append(botao);
  }
}

function atualizarInventario() {
  const selecionado = seletorEquipamento.value;
  const disponiveis = equipamentos.filter(item => item.emprestimo_aberto === null);
  seletorEquipamento.replaceChildren(new Option('Selecione', ''));
  inventario.replaceChildren();

  for (const item of equipamentos) {
    const disponivel = item.emprestimo_aberto === null;
    const linha = document.createElement('li');
    linha.textContent = `${item.nome} · ${item.patrimonio} · ${item.categoria} · ${disponivel ? 'Disponível' : 'Emprestado'}`;
    inventario.append(linha);
    if (disponivel) seletorEquipamento.add(new Option(`${item.nome} · ${item.patrimonio}`, item.id));
  }

  if (disponiveis.some(item => String(item.id) === selecionado)) seletorEquipamento.value = selecionado;
  document.querySelector('#inventario-vazio').hidden = equipamentos.length > 0;
  document.querySelector('#disponiveis').textContent = disponiveis.length;
  document.querySelector('#emprestados').textContent = equipamentos.length - disponiveis.length;
  document.querySelector('#atrasados').textContent = emprestimos.filter(item => item.status === 'atrasado').length;
}

async function carregar() {
  [equipamentos, emprestimos] = await Promise.all([
    requisitar('/api/equipamentos'),
    requisitar('/api/emprestimos'),
  ]);
  atualizarInventario();
  atualizarHistorico();
}

async function executar(botao, acao, mensagem, formulario) {
  botao.disabled = true;
  avisar('');
  try {
    await acao();
    formulario?.reset();
    avisar(mensagem);
    try {
      await carregar();
    } catch {
      avisar(`${mensagem} Recarregue a página pra atualizar a lista.`, true);
    }
  } catch (erro) {
    avisar(erro.message, true);
  } finally {
    botao.disabled = false;
  }
}

cadastro.addEventListener('submit', evento => {
  evento.preventDefault();
  const dados = Object.fromEntries(new FormData(cadastro));
  executar(evento.submitter, () => requisitar('/api/equipamentos', 'POST', dados), 'Equipamento cadastrado.', cadastro);
});

retirada.addEventListener('submit', evento => {
  evento.preventDefault();
  const { equipamento, responsavel, prazo } = Object.fromEntries(new FormData(retirada));
  executar(
    evento.submitter,
    () => requisitar(`/api/equipamentos/${equipamento}/emprestimos`, 'POST', { responsavel, prazo }),
    'Empréstimo registrado.',
    retirada,
  );
});

filtro.addEventListener('change', atualizarHistorico);
carregar().catch(() => avisar('Não consegui carregar os dados. Recarregue a página pra tentar de novo.', true));
