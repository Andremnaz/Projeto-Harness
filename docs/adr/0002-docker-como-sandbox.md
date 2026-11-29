# ADR 0002 — Docker como sandbox dos projetos e do agente

- **Estado:** aceite
- **Data:** 2026-11-29

## Contexto

O enunciado pede um "ambiente de execução reproduzível e isolado, através de uma sandbox,
contentor ou máquina virtual". No nosso projeto há duas razões para isso:

1. **Reprodutibilidade**: o `mvn verify` tem de dar o mesmo
   resultado no PC de cada um, na CI e na máquina do professor, mesmo que tenham versões
   diferentes de Java ou Maven, ou nenhuma instalada.
2. **Segurança do agente**: o `harness fix` vai pôr um modelo de IA a alterar código e a
   correr builds. Um modelo pode errar. Os comandos não podem correr com acesso ao resto
   do computador nem à internet.

## Decisão

Cada projeto gerado inclui um `Dockerfile` que:

- parte de `maven:3.9.9-eclipse-temurin-21`, **fixado por digest** (`@sha256:...`), para
  ser exatamente a mesma imagem mesmo que a tag seja republicada;
- descarrega todas as dependências durante o `docker build` (com cache por camadas: só
  repete quando o `pom.xml` muda);
- corre `mvn -o verify` (offline) por defeito.

A verificação corre sempre com:

```bash
docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD":/app <imagem>
```

- `--network none`: sem internet (o agente não pode descarregar nada nem enviar código);
- `-v "$PWD":/app`: o contentor só vê a pasta do projeto;
- `-u`: não corre como root, e os ficheiros criados ficam do utilizador;
- `--rm`: o contentor é apagado no fim.

Na Fase 3, a harness passa a correr estes comandos sozinha (`harness/sandbox.py`), para
que ninguém tenha de se lembrar das opções de segurança.

## Alternativas consideradas

| Alternativa | Porque não |
|---|---|
| **Máquina virtual** (VirtualBox, Vagrant) | Isolamento mais forte (kernel próprio), mas ocupa GBs, arranca em minutos e é lenta a iterar. Para correr uma build dezenas de vezes num ciclo de correção, é demasiado pesada. |
| **Nix** | Reprodutibilidade ainda maior, mas não isola o processo (o agente continuaria a correr no PC) e tem uma curva de aprendizagem alta. |
| **Sem sandbox** (Java/Maven locais) | Simples, mas não é reproduzível nem seguro para o agente. Fica como opção `--sem-docker` só para diagnóstico. |

## Consequências

- **+** Basta ter Docker: não é preciso instalar Java nem Maven.
- **+** O agente não toca no resto do sistema nem na rede.
- **+** O mesmo ambiente no PC, na CI e no agente.
- **−** Os contentores partilham o kernel do host: o isolamento é menor do que numa VM.
  Uma falha no kernel poderia permitir sair do contentor.
- **−** A primeira construção da imagem demora (~1–2 min) e precisa de internet.
- **−** Quem não tiver Docker fica com a opção sem sandbox (menos segura).
