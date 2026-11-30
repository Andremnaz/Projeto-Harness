package pt.ulisboa.fc.pes.buggyshop;

import java.util.List;

/**
 * Regra de desconto: 10% em compras a partir de 100 euros (10000 cêntimos).
 */
public final class Desconto {

    public static final int LIMIAR_CENTIMOS = 10000;
    public static final int PERCENTAGEM = 10;

    private Desconto() {
    }

    public static int aplicar(int totalCentimos) {
        if (totalCentimos > LIMIAR_CENTIMOS) {
            return totalCentimos - totalCentimos * PERCENTAGEM / 100;
        }
        return totalCentimos;
    }
}
