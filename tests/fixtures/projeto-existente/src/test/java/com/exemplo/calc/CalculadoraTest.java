package com.exemplo.calc;

import static org.junit.Assert.assertEquals;

import java.util.List;
import org.junit.Test;

public class CalculadoraTest {

    @Test
    public void somaUmaLista() {
        assertEquals(6, new Calculadora().somar(List.of(1, 2, 3)));
    }

    @Test
    public void divideDoisNumeros() {
        assertEquals(4, new Calculadora().dividir(8, 2));
    }
}
