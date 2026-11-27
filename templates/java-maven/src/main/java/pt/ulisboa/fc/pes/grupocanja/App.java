package pt.ulisboa.fc.pes.grupocanja;

/*
 * Exemplo gerado pela harness. Substitua pelo código do seu projeto.
 *
 * Serve de walking skeleton: o mínimo de código para que o "mvn verify" corra
 * todas as ferramentas (compilação, testes, cobertura, Checkstyle, PMD) desde o primeiro
 * commit, e para mostrar ao programador e ao agente o estilo esperado.
 */

/**
 * Classe utilitária de exemplo: só tem métodos static.
 */
public final class App {

    // Construtor privado: impede "new App()". Sem ele, o Java criava um construtor
    // public escondido e o PMD queixava-se (regra UseUtilityClass).
    private App() {
    }

    /**
     * Soma dois inteiros. Exemplo de método simples, sem decisões.
     */
    public static int soma(int a, int b) {
        return a + b;
    }

    /**
     * Devolve o maior de dois inteiros. Tem um if com dois ramos, para o JaCoCo
     * mostrar a cobertura de cada um (os testes devem passar pelos dois).
     */
    public static int maior(int a, int b) {
        // Chavetas obrigatórias, mesmo com uma só linha (regra NeedBraces do Checkstyle).
        if (a >= b) {
            return a;
        }
        return b;
    }

    /**
     * Ponto de entrada do programa.
     */
    public static void main(String[] args) {
        System.out.println("2 + 3 = " + soma(2, 3));
        System.out.println("maior(4, 7) = " + maior(4, 7));
    }
}
