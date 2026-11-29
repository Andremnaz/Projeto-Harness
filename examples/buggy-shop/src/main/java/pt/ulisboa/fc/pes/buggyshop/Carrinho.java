package pt.ulisboa.fc.pes.buggyshop;

import java.util.*;

/**
 * Carrinho de compras: produtos e quantidades.
 */
public class Carrinho {

    private final Map<Produto, Integer> itens = new LinkedHashMap<>();

    public void adicionar(Produto produto, int quantidade) {
        if (quantidade <= 0)
            throw new IllegalArgumentException("quantidade tem de ser positiva");
        itens.merge(produto, quantidade, Integer::sum);
    }

    public Map<Produto, Integer> getItens() {
        return Collections.unmodifiableMap(itens);
    }

    public int totalCentimos() {
        int total = 0;
        int numeroDeItens = 0;
        for (Map.Entry<Produto, Integer> item : itens.entrySet()) {
            total += item.getKey().getPrecoCentimos() * item.getValue();
        }
        return total;
    }
}
