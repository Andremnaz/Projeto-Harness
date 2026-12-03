package com.exemplo.datas;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class EstacaoTest {

    @Test
    void janeiroEInverno() {
        assertEquals("inverno", Estacao.doMes(1));
    }

    @Test
    void abrilEPrimavera() {
        assertEquals("primavera", Estacao.doMes(4));
    }

    @Test
    void julhoEVerao() {
        assertEquals("verão", Estacao.doMes(7));
    }

    @Test
    void outubroEOutono() {
        assertEquals("outono", Estacao.doMes(10));
    }

    @Test
    void mesInvalido() {
        assertThrows(IllegalArgumentException.class, () -> Estacao.doMes(13));
    }
}
