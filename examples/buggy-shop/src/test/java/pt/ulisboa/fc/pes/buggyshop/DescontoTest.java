package pt.ulisboa.fc.pes.buggyshop;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DescontoTest {

    @Test
    void semDescontoAbaixoDe100Euros() {
        assertEquals(9999, Desconto.aplicar(9999));
    }

    @Test
    void descontoExatamenteEm100Euros() {
        assertEquals(9000, Desconto.aplicar(10000));
    }

    @Test
    void descontoAcimaDe100Euros() {
        assertEquals(18000, Desconto.aplicar(20000));
    }
}
