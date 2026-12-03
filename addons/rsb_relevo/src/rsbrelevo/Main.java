package rsbrelevo;

/** Executado pelo ZombieBuddy quando o mod carrega: só registra a versão no console.txt. */
public final class Main {
    private Main() {}

    public static void main(String[] args) {
        Relevo.log("versão " + Relevo.VERSAO + " carregada (relevo visual do Viewpoint nos mapas RSB)");
    }
}
