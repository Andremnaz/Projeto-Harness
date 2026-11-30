package pt.ulisboa.fc.pes.buggyshop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutTest {

    /**
     * Stub do pagamento (t5): substitui o serviço real e devolve sempre a resposta
     * que o teste quer, guardando o valor que lhe pediram para cobrar.
     */
    private static final class PagamentoFalso implements Pagamento {
        private final boolean aceita;
        private int valorCobrado = -1;

        PagamentoFalso(boolean aceita) {
            this.aceita = aceita;
        }

        @Override
        public boolean cobrar(int valorCentimos) {
            valorCobrado = valorCentimos;
            return aceita;
        }
    }

    private final Produto livro = new Produto("livro", 6000);
    private Stock stock;
    private Carrinho carrinho;

    @BeforeEach
    void preparar() {
        stock = new Stock();
        stock.repor(livro, 5);
        carrinho = new Carrinho();
        carrinho.adicionar(livro, 2);
    }

    @Test
    void compraAceiteRetiraStock() {
        Checkout checkout = new Checkout(stock, new PagamentoFalso(true));
        assertTrue(checkout.finalizar(carrinho));
        assertEquals(3, stock.quantidade(livro));
    }

    @Test
    void compraAceiteCobraComDesconto() {
        PagamentoFalso pagamento = new PagamentoFalso(true);
        new Checkout(stock, pagamento).finalizar(carrinho);
        assertEquals(10800, pagamento.valorCobrado);
    }

    @Test
    void compraRecusadaNaoAlteraStock() {
        Checkout checkout = new Checkout(stock, new PagamentoFalso(false));
        assertFalse(checkout.finalizar(carrinho));
        assertEquals(5, stock.quantidade(livro));
    }
}
