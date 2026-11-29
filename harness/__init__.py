#Harness PES: cria e mantém projetos Java/Maven com um agente de IA local.

#A existência deste ficheiro faz da pasta harness/ um package Python, o que permite
#"import harness.cli" e correr a harness com "python3 -m harness".
#Módulos:
#    cli       lê os argumentos do terminal e chama o comando certo (new, check, fix)
#   scaffold  cria um projeto novo a partir de templates/java-maven  (comando new)


__version__ = "0.2.0" # harness --version
