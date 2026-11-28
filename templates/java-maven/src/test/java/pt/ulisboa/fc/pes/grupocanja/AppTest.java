// Mesmo package da App 
package pt.ulisboa.fc.pes.grupocanja;

// import static: permite escrever assertEquals em vez de Assertions.assertEquals.
// Nada de "import ...*" (AvoidStarImport) nem imports por usar (UnusedImports).
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

/*
 * Exemplo gerado pela harness. Substitua pelos testes do seu projeto.
 *
 * Testes unitários: pequenos, rápidos e sobre uma
 * unidade isolada. O nome da classe tem de acabar em "Test" para o surefire a correr.
 */
class AppTest {

    // Cada método com @Test é um teste. O nome descreve o caso: é o que aparece no
    // relatório quando falha. assertEquals(esperado, obtido).

    @Test
    void somaDoisPositivos() {
        assertEquals(5, App.soma(2, 3));
    }

    @Test
    void somaComNegativo() {
        assertEquals(-1, App.soma(2, -3));
    }

    // Os dois testes seguintes passam pelos dois ramos do if de App.maior,
    // por isso o JaCoCo mostra 100% de cobertura de ramos.

    @Test
    void maiorQuandoOPrimeiroEMaior() {
        assertEquals(9, App.maior(9, 4));
    }

    @Test
    void maiorQuandoOSegundoEMaior() {
        assertEquals(7, App.maior(4, 7));
    }
}
