package pt.ulisboa.fc.pes.buggyshop;

import java.util.List;

/**
 * Relatórios de vendas.
 */
public final class Relatorio {

    private Relatorio() {
    }

    public static String resumoDiario(List<Integer> vendasCentimos) {
        int total = 0;
        int maior = 0;
        for (int venda : vendasCentimos) {
            total += venda;
            if (venda > maior) {
                maior = venda;
            }
        }
        int media = vendasCentimos.isEmpty() ? 0 : total / vendasCentimos.size();
        return "vendas=" + vendasCentimos.size() + " total=" + total + " media=" + media
            + " maior=" + maior;
    }

    public static String resumoSemanal(List<Integer> vendasCentimos) {
        int total = 0;
        int maior = 0;
        for (int venda : vendasCentimos) {
            total += venda;
            if (venda > maior) {
                maior = venda;
            }
        }
        int media = vendasCentimos.isEmpty() ? 0 : total / vendasCentimos.size();
        return "vendas=" + vendasCentimos.size() + " total=" + total + " media=" + media
            + " maior=" + maior;
    }

    public static int Total_Centimos(List<Integer> vendasCentimos) {
        int total = 0;
        for (int venda : vendasCentimos) {
            total += venda;
        }
        return total;
    }
}
