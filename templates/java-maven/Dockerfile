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

# "Aquecer" a cache: corre o Maven num mini-projeto descartável (uma classe e um teste
# vazios) com o pom.xml do projeto, só para descarregar TUDO o que o "harness check" vai
# precisar offline: as dependências do projeto, o compilador, o surefire, o jar e as
# ferramentas de qualidade. Estas também são chamadas explicitamente, com as MESMAS versões
# fixas que o check usa (harness/diagnose.py), para projetos que não as têm no pom.xml.
#
# São PASSOS INDEPENDENTES: se um falhar, os outros correm na mesma (antes era um só
# comando, e num projeto com o JaCoCo no pom os dois agentes de cobertura rebentavam a JVM
# dos testes, a build parava e o plugin do .jar nunca era descarregado; ver issue #6).
# Nenhum passo junta o JaCoCo do pom com o da harness numa execução de testes.
#   1. dependências e plugins declarados no pom;
#   2. compilar e empacotar (jar), sem testes;
#   3. testes, só com o que o pom define (descarrega os providers do surefire/JUnit);
#   4. as ferramentas da harness chamadas explicitamente (JaCoCo, Checkstyle, PMD, CPD).
# O teste vazio é escrito para a versão do JUnit que o projeto usa (5 ou 4). Um passo que
# falhe escreve um AVISO no docker build; a imagem é criada na mesma e o check mostra o erro.
RUN mkdir -p src/main/java/aquecer src/test/java/aquecer \
    && printf 'package aquecer;\n\npublic final class A {\n    private A() {\n    }\n}\n' \
       > src/main/java/aquecer/A.java \
    && if grep -q "junit-jupiter" pom.xml; then \
         printf 'package aquecer;\n\nimport org.junit.jupiter.api.Test;\n\nclass ATest {\n    @Test\n    void vazio() {\n    }\n}\n' \
           > src/test/java/aquecer/ATest.java; \
       elif grep -q "<artifactId>junit</artifactId>" pom.xml; then \
         printf 'package aquecer;\n\nimport org.junit.Test;\n\npublic class ATest {\n    @Test\n    public void vazio() {\n    }\n}\n' \
           > src/test/java/aquecer/ATest.java; \
       fi \
    && SEM_FALHAS="-Dmaven.test.failure.ignore=true -Dcheckstyle.failOnViolation=false \
       -Dpmd.failOnViolation=false -Dcpd.failOnViolation=false" \
    && (mvn -q dependency:go-offline \
        || echo "AVISO (aquecimento 1/4): falhou o download das dependências") \
    && (mvn -q verify -DskipTests $SEM_FALHAS \
        || echo "AVISO (aquecimento 2/4): falhou compilar/empacotar") \
    && (mvn -q test $SEM_FALHAS \
        || echo "AVISO (aquecimento 3/4): falharam os testes do mini-projeto") \
    && (mvn -q \
          org.jacoco:jacoco-maven-plugin:0.8.12:prepare-agent \
          org.jacoco:jacoco-maven-plugin:0.8.12:report \
          org.apache.maven.plugins:maven-checkstyle-plugin:3.6.0:check \
          -Dcheckstyle.config.location=checkstyle.xml \
          org.apache.maven.plugins:maven-pmd-plugin:3.26.0:check \
          org.apache.maven.plugins:maven-pmd-plugin:3.26.0:cpd-check \
          $SEM_FALHAS \
        || echo "AVISO (aquecimento 4/4): falharam as ferramentas de qualidade") \
    && rm -rf /aquecer \
    && chmod -R a+rwX /opt/m2

WORKDIR /app

# Comando por defeito: "mvn verify" em modo offline (-o), porque tudo o que é preciso já
# está na imagem. Funciona com --network none.
CMD ["mvn", "-o", "verify"]
