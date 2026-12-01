const $ = (id) => document.getElementById(id);

function mostrarTela() {
  const logado = Boolean(sessionStorage.getItem("token"));
  $("tela-login").hidden = logado;
  $("tela-consulta").hidden = !logado;
  $("tela-cadastro").hidden = logado;
  $("tela-admin").hidden = sessionStorage.getItem("papel") !== "administrador";
  $("usuario").textContent = logado ? `Perfil: ${sessionStorage.getItem("papel")}` : "";
}

function sair() {
  sessionStorage.clear();
  $("linhas").replaceChildren();
  $("resumo").textContent = "";
  $("aviso").textContent = "";
  $("form-admin").reset();
  mostrarTela();
}

$("form-login").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  $("mensagem").textContent = "";
  $("aviso").textContent = "";
  try {
    const resposta = await fetch("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ login: $("login").value.trim(), senha: $("senha").value }),
    });
    if (resposta.status === 401) throw new Error("Login ou senha incorretos.");
    if (!resposta.ok) throw new Error(`Erro no servidor (${resposta.status}).`);
    const dados = await resposta.json();
    sessionStorage.setItem("token", dados.token);
    sessionStorage.setItem("papel", dados.papel);
    $("senha").value = "";
    mostrarTela();
  } catch (erro) {
    $("mensagem").textContent = erro.message;
  }
});

$("form-consulta").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  $("mensagem").textContent = "";
  $("linhas").replaceChildren();
  $("resumo").textContent = "Consultando...";
  try {
    const parametros = new URLSearchParams({ inicio: $("inicio").value, fim: $("fim").value });
    const resposta = await fetch(`/api/dados/leituras?${parametros}`, {
      headers: { Authorization: `Bearer ${sessionStorage.getItem("token")}` },
    });
    if (resposta.status === 401) {
      sair();
      throw new Error("Sessão expirada. Entre novamente.");
    }
    if (resposta.status === 422) throw new Error("Período inválido: o início deve ser anterior ao fim.");
    if (!resposta.ok) throw new Error(`Erro no servidor (${resposta.status}).`);
    const leituras = await resposta.json();
    for (const l of leituras) {
      const linha = $("linhas").insertRow();
      const horario = new Date(l.horario).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" });
      for (const valor of [horario, l.temperatura, l.umidade, l.pressao, l.rssi]) {
        linha.insertCell().textContent = valor ?? "-";
      }
    }
    $("resumo").textContent = `${leituras.length} leitura(s) encontrada(s).`;
  } catch (erro) {
    $("resumo").textContent = "";
    $("mensagem").textContent = erro.message;
  }
});

async function cadastrar(rota, corpo, formulario) {
  $("mensagem").textContent = "";
  $("aviso").textContent = "";
  const cabecalhos = { "Content-Type": "application/json" };
  const token = sessionStorage.getItem("token");
  if (token) cabecalhos.Authorization = `Bearer ${token}`;
  try {
    const resposta = await fetch(rota, { method: "POST", headers: cabecalhos, body: JSON.stringify(corpo) });
    if (resposta.status === 401) {
      sair();
      throw new Error("Sessão expirada. Entre novamente.");
    }
    if (resposta.status === 403) throw new Error("Apenas administradores podem fazer esse cadastro.");
    if (resposta.status === 409) throw new Error("Esse login já existe.");
    if (resposta.status === 422) throw new Error("Use um login de 3 a 50 caracteres e uma senha de 8 a 72.");
    if (!resposta.ok) throw new Error(`Erro no servidor (${resposta.status}).`);
    formulario.reset();
    $("aviso").textContent = `Usuário ${corpo.login} cadastrado.`;
  } catch (erro) {
    $("mensagem").textContent = erro.message;
  }
}

$("form-cadastro").addEventListener("submit", (evento) => {
  evento.preventDefault();
  if ($("nova-senha").value !== $("confirma-senha").value) {
    $("aviso").textContent = "";
    $("mensagem").textContent = "As senhas não são iguais.";
    return;
  }
  const corpo = { login: $("novo-login").value.trim(), senha: $("nova-senha").value };
  cadastrar("/api/auth/registrar", corpo, evento.target);
});

$("form-admin").addEventListener("submit", (evento) => {
  evento.preventDefault();
  const corpo = {
    login: $("admin-login").value.trim(),
    senha: $("admin-senha").value,
    papel: $("admin-papel").value,
  };
  cadastrar("/api/auth/usuarios", corpo, evento.target);
});

$("sair").addEventListener("click", sair);
mostrarTela();
