package com.exemplo.datas;

/**
 * Estação do ano de um mês (1 a 12), no hemisfério norte.
 */
public final class Estacao {

    private Estacao() {
    }

    public static String doMes(int mes) {
        if (mes < 1 || mes > 12) {
            throw new IllegalArgumentException("mês inválido: " + mes);
        }
        if (mes <= 2 || mes == 12) {
            return "inverno";
        }
        if (mes <= 5) {
            return "primavera";
        }
        return mes <= 8 ? "verão" : "outono";
    }
}
