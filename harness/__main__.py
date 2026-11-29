# Corre quando se escreve "python3 -m harness". 
#Este ficheiro limita se a chamar a funcao main() em cli.py.
from harness.cli import main

# O número devolvido do main() (0 = correu bem, diferente de 0 = erro) passa a ser o
# código de saída do programa. A CI e os scripts usam-no para saber se algo falhou,
# tal como o Maven devolve 1 quando a build falha.
raise SystemExit(main())
