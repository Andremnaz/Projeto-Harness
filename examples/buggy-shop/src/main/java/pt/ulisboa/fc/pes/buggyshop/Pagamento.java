package pt.ulisboa.fc.pes.buggyshop;

/**
 * Serviço de pagamento (num sistema real, um banco ou um MB Way).
 */
public interface Pagamento {

    /**
     * Tenta cobrar o valor. Devolve true se o pagamento foi aceite.
     */
    boolean cobrar(int valorCentimos);
}
