package pt.ulisboa.fc.pes.buggyshop;

import java.util.Map;

/**
 * Finaliza uma compra: aplica o desconto, cobra o pagamento e retira o stock.
 */
public class Checkout {

    private final Stock stock;
    private final Pagamento pagamento;

    public Checkout(Stock stock, Pagamento pagamento) {
        this.stock = stock;
        this.pagamento = pagamento;
    }

    /**
     * Devolve true se a compra foi concluída. Uma compra recusada não deve alterar o stock.
     */
    public boolean finalizar(Carrinho carrinho) {
        for (Map.Entry<Produto, Integer> item : carrinho.getItens().entrySet()) {
            stock.retirar(item.getKey(), item.getValue());
        }
        int valor = Desconto.aplicar(carrinho.totalCentimos());
        return pagamento.cobrar(valor);
    }
}
