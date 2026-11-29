package pt.ulisboa.fc.pes.buggyshop;

/**
 * Um produto da loja. O preço está em cêntimos para evitar erros de arredondamento.
 */
public final class Produto {

    private final String nome;
    private final int precoCentimos;

    public Produto(String nome, int precoCentimos) {
        this.nome = nome;
        this.precoCentimos = precoCentimos;
    }

    public String getNome() {
        return nome;
    }

    public int getPrecoCentimos() {
        return precoCentimos;
    }
}
