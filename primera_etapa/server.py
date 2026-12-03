import asyncio

async def handle_client(reader, writer):
    peername = writer.get_extra_info('peername')
    print(f"\n[+] Nodo conectado desde: {peername}")
    
    try:
        while True:
            data = await reader.readline()
            if not data:
                break
            # Decodifica la línea y elimina espacios/saltos extra
            mensaje = data.decode('utf-8', errors='ignore').strip()
            print(f"[{peername[0]}] {mensaje}")
    except asyncio.CancelledError:
        pass
    finally:
        print(f"\n[-] Nodo desconectado: {peername}")
        writer.close()
        await writer.wait_closed()

async def main():
    # Escucha en todas las interfaces de red en el puerto 5000
    server = await asyncio.start_server(handle_client, '0.0.0.0', 5000)
    
    addr = server.sockets[0].getsockname()
    print(f"Servidor de logs escuchando en {addr}...")

    async with server:
        await server.serve_forever()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nServidor detenido por el usuario.")
