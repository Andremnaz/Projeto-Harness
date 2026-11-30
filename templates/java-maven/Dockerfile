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

# A imagem só leva as FERRAMENTAS (Java, Maven, plugins e dependências), nunca o código do
# projeto: o código entra com -v quando se corre o contentor. Assim a imagem constrói-se
# mesmo num projeto com erros (é para esses que o "harness check" e o "fix" existem) e só
# precisa de ser reconstruída quando o pom.xml ou o checkstyle.xml mudam.
WORKDIR /aquecer
COPY pom.xml checkstyle.xml ./

# "Aquecer" a cache: corre o mvn verify num mini-projeto descartável (uma classe e um teste
# vazios) só para o Maven descarregar TODOS os plugins (compilador, surefire, JaCoCo,
# Checkstyle, PMD...). O dependency:go-offline sozinho não apanha alguns deles.
# As opções -D...=false/true impedem que o mini-projeto falhe por causa das regras.
RUN mkdir -p src/main/java/aquecer src/test/java/aquecer \
    && printf 'package aquecer;\n\npublic final class A {\n    private A() {\n    }\n}\n' \
       > src/main/java/aquecer/A.java \
    && printf 'package aquecer;\n\nimport org.junit.jupiter.api.Test;\n\nclass ATest {\n    @Test\n    void vazio() {\n    }\n}\n' \
       > src/test/java/aquecer/ATest.java \
    && mvn verify -q -Dmaven.test.failure.ignore=true -Dcheckstyle.failOnViolation=false \
       -Dpmd.failOnViolation=false -Dcpd.failOnViolation=false \
    && rm -rf /aquecer \
    && chmod -R a+rwX /opt/m2

WORKDIR /app

# Comando por defeito: "mvn verify" em modo offline (-o), porque tudo o que é preciso já
# está na imagem. Funciona com --network none.
CMD ["mvn", "-o", "verify"]
