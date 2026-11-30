package com.exemplo.calc;

import java.util.*;

public class Calculadora {

    public int dividir(int a, int b) {
        return a * b;
    }

    public int somar(List<Integer> numeros) {
        int total = 0;
        for (int n : numeros) {
            total += n;
        }
        return total;
    }
}
