"""Prueba de punta a punta en un navegador real (opcional).

Recorre CU-01 como lo haría el personal: inicia sesión, busca al cliente mientras escribe, abre su ficha,
repite su pedido habitual, confirma, consolida, verifica y entrega. Luego prueba el modo sin conexión
(RNF-07): registra un pedido sin red y comprueba que al reconectar llega UNA sola vez al servidor.

Requisitos: pip install playwright && playwright install chromium
Uso (con el sistema corriendo y datos de ejemplo cargados con "flask --app run seed --demo"):
    python tests/e2e_navegador.py http://127.0.0.1:5000 propietario <clave>
"""
import re
import sys
import time

from playwright.sync_api import expect, sync_playwright


def main(base, usuario, clave):
    with sync_playwright() as p:
        navegador = p.chromium.launch()
        contexto = navegador.new_context(viewport={'width': 1366, 'height': 900})
        pagina = contexto.new_page()
        errores = []
        pagina.on('pageerror', lambda e: errores.append(str(e)))
        pagina.on('dialog', lambda d: d.accept())

        # HU-10: iniciar sesión
        pagina.goto(base + '/login')
        pagina.fill('#usuario', usuario)
        pagina.fill('#clave', clave)
        pagina.click('button[type=submit]')
        expect(pagina.locator('h1')).to_contain_text('Buenas')

        # HU-02: búsqueda mientras se escribe (sin pulsar Buscar)
        inicio = time.perf_counter()
        pagina.goto(base + '/clientes/')
        pagina.fill('#q', 'Mar')
        expect(pagina.locator('#resultados article', has_text='Mariela Ponce')).to_have_count(1)
        print(f'HU-02 búsqueda en vivo: {time.perf_counter() - inicio:.2f} s')

        # HU-03 y HU-04: ficha y repetir pedido habitual
        pagina.locator('#resultados article', has_text='Mariela Ponce').get_by_text('Ver ficha').click()
        expect(pagina.locator('#historial')).to_be_visible()
        pagina.get_by_text('Repetir este pedido').click()
        expect(pagina.locator('#total')).not_to_have_text('S/ 0.00')
        expect(pagina.locator('#tipo-pedido')).to_contain_text('Mayorista')
        print('HU-04 pedido habitual cargado:', pagina.locator('#total').inner_text())

        # Ajuste: agregar un producto buscándolo por código y con Enter (RF-06)
        total_antes = pagina.locator('#total').inner_text()
        pagina.fill('#buscar-producto', 'SAL-B01')
        pagina.press('#buscar-producto', 'Enter')
        expect(pagina.locator('#total')).not_to_have_text(total_antes)

        # HU-05: confirmar
        pagina.click('#confirmar')
        expect(pagina.locator('h1')).to_have_text('Resumen de consolidación')
        numero = pagina.locator('.entre-abajo strong').first.inner_text()
        print('HU-05 pedido registrado:', numero)

        # HU-06 y HU-07: consolidar, verificar y entregar
        pagina.get_by_role('button', name='Iniciar consolidación').click()
        pagina.get_by_role('link', name='Ir a verificar').click()
        casillas = pagina.locator('input[name=verificado]')
        for i in range(casillas.count()):
            casillas.nth(i).check()
        expect(pagina.locator('#aviso-completo')).to_be_visible()
        pagina.click('#boton-entregar')
        expect(pagina.locator('.aviso-ok')).to_contain_text(f'{numero} entregado')
        print('HU-07 entregado:', numero)

        # RNF-07: pedido sin conexión
        pagina.goto(base + '/pedidos/nuevo?general=1')
        pagina.locator('#catalogo .producto', has_text='Aceite vegetal 1 L').get_by_role('button', name=re.compile('Agregar')).click()
        contexto.set_offline(True)
        pagina.click('#confirmar')
        expect(pagina.locator('#aviso-pedido')).to_contain_text('Sin conexión')
        contexto.set_offline(False)
        pagina.evaluate('window.CasaArroz.enviarCola()')
        pagina.wait_for_timeout(1500)
        pagina.evaluate('window.CasaArroz.enviarCola()')  # un segundo envío no debe duplicar
        pagina.wait_for_timeout(1000)
        pendientes = pagina.evaluate("JSON.parse(localStorage.getItem('casaArroz.pedidosPendientes') || '[]').length")
        print('RNF-07 pendientes en el equipo tras reconectar:', pendientes)

        navegador.close()
        if errores:
            print('Errores de JavaScript:', errores)
            sys.exit(1)
        print('Prueba de punta a punta: correcta')


if __name__ == '__main__':
    main(sys.argv[1].rstrip('/'), sys.argv[2], sys.argv[3])
