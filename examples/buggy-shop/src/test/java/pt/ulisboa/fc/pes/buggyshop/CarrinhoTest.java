package pt.ulisboa.fc.pes.buggyshop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class CarrinhoTest {

    private final Produto livro = new Produto("livro", 1500);
    private final Produto caneta = new Produto("caneta", 200);

    @Test
    void totalSomaPrecoVezesQuantidade() {
        Carrinho carrinho = new Carrinho();
        carrinho.adicionar(livro, 2);
        carrinho.adicionar(caneta, 3);
        assertEquals(3600, carrinho.totalCentimos());
    }

    @Test
    void adicionarOMesmoProdutoSomaQuantidades() {
        Carrinho carrinho = new Carrinho();
        carrinho.adicionar(livro, 1);
        carrinho.adicionar(livro, 1);
        assertEquals(2, carrinho.getItens().get(livro));
    }

    @Test
    void quantidadeZeroERecusada() {
        Carrinho carrinho = new Carrinho();
        assertThrows(IllegalArgumentException.class, () -> carrinho.adicionar(livro, 0));
    }
}
