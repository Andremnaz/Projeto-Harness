package pt.ulisboa.fc.pes.buggyshop;

import java.util.HashMap;
import java.util.Map;

/**
 * Quantidades disponíveis de cada produto.
 */
public class Stock {

    private final Map<Produto, Integer> quantidades = new HashMap<>();

    public void repor(Produto produto, int quantidade) {
        quantidades.merge(produto, quantidade, Integer::sum);
    }

    public int quantidade(Produto produto) {
        return quantidades.getOrDefault(produto, 0);
    }

    public void retirar(Produto produto, int quantidade) {
        int atual = quantidade(produto);
        if (atual < quantidade) {
            throw new IllegalStateException("stock insuficiente de " + produto.getNome());
        }
        quantidades.put(produto, atual - quantidade);
    }
}
