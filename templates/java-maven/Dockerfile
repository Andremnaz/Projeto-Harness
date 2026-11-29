# Sandbox do projeto: um contentor com Java 21 e Maven, igual em todas as máquinas.
# Quem tem Docker não precisa de instalar Java nem Maven, e o resultado do "mvn verify"
# é o mesmo no PC de cada um, na CI e para o agente de IA.
#
# Construir a imagem (uma vez, ou quando o pom.xml muda):
#     docker build -t meu-projeto .
#
# Verificar o código ATUAL da pasta, sem rede (é assim que o agente vai trabalhar):
#     docker run --rm --network none -u "$(id -u):$(id -g)" -v "$PWD":/app meu-projeto
#
#   --network none          sem internet: o contentor só vê o projeto
#   -u "$(id -u):$(id -g)"  corre como o teu utilizador (o target/ não fica do root)
#   -v "$PWD":/app          a pasta do projeto aparece dentro do contentor em /app

# Imagem base com versão FIXA: a tag diz a versão e o digest (sha256) garante que é
# exatamente a mesma imagem, mesmo que alguém volte a publicar a tag (reprodutibilidade).
FROM maven:3.9.9-eclipse-temurin-21@sha256:3a4ab3276a087bf276f79cae96b1af04f53731bec53fb2e651aca79e4b10211e

# Repositório local do Maven numa pasta partilhada (em vez de /root/.m2), para que
# qualquer utilizador (-u) consiga usar as dependências já descarregadas.
# MAVEN_ARGS é lido pelo Maven 3.9 em todas as execuções.
ENV MAVEN_ARGS="-B -Dmaven.repo.local=/opt/m2"

WORKDIR /app

# 1- Só o pom.xml e as regras primeiro: esta camada fica em cache e as dependências só
#    voltam a ser descarregadas quando o pom.xml muda (não quando muda o código).
COPY pom.xml checkstyle.xml ./
RUN mvn dependency:go-offline -q

# 2- O código. A build completa aqui descarrega o resto dos plugins (que o go-offline
#    não apanha) e prova logo que a imagem consegue compilar e testar o projeto.
COPY src ./src
RUN mvn verify -q && rm -rf target \
    && chmod -R a+rwX /opt/m2

# Comando por defeito: "mvn verify" em modo offline (-o), porque tudo o que é preciso já
# está na imagem. Funciona com --network none.
CMD ["mvn", "-o", "verify"]
