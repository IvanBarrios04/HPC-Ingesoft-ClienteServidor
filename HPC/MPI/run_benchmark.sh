#!/usr/bin/env bash
# run_benchmark.sh - barrido de desempeño de mpi_matmul que se puede reanudar.
#
# El laboratorio de AWS Academy se apaga a las 4 horas, así que el barrido no
# alcanza a correr de una sola vez. Por eso:
#   - Cada corrida (N, procesos, repetición) se guarda en resultados_mpi.csv
#     apenas termina.
#   - Al volver a correr el script, primero revisa el CSV, cuenta lo que ya está
#     y solo ejecuta las corridas que faltan.
#   - Si una corrida se corta a la mitad, no queda guardada y se repite.
#
# Uso (como cluser, en head):
#   ./run_benchmark.sh --estado                    # solo muestra cuánto falta
#   nohup ./run_benchmark.sh > progreso.log 2>&1 & # corre lo que falta, aunque cierres PowerShell
#   tail -f progreso.log                           # ver el avance (Ctrl+C para dejar de mirar)

set -u
cd "$(dirname "$(readlink -f "$0")")"

BIN="$PWD/mpi_matmul"
CSV="resultados_mpi.csv"
LOG_MPI="reparto_mpi.log"
HOSTS="head,wn1,wn2,wn3"
SIZES=(500 1000 2000 4000)
PROCS=(1 2 4 8)
REPS=10
HEADER="n,procesos,repeticion,tiempo_total_s,tiempo_calculo_s,tiempo_comunicacion_s,checksum,fecha"

[ -s "$CSV" ] || echo "$HEADER" > "$CSV"

ya_hecha() { grep -q "^$1,$2,$3," "$CSV"; }

total=0
hechas=0
for n in "${SIZES[@]}"; do
  for p in "${PROCS[@]}"; do
    for r in $(seq 1 "$REPS"); do
      total=$((total + 1))
      if ya_hecha "$n" "$p" "$r"; then hechas=$((hechas + 1)); fi
    done
  done
done
echo "Avance: $hechas de $total corridas guardadas en $CSV (faltan $((total - hechas)))."

if [ "${1:-}" = "--estado" ]; then exit 0; fi
if [ "$hechas" -eq "$total" ]; then echo "No falta nada. Barrido completo."; exit 0; fi

# No hay carpeta compartida: el programa tiene que estar en todos los nodos.
for h in ${HOSTS//,/ }; do
  if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$h" test -x "$BIN"; then
    echo "ERROR: no encuentro $BIN en $h. Cópialo con: scp $BIN $h:$BIN"
    exit 1
  fi
done

for n in "${SIZES[@]}"; do
  for p in "${PROCS[@]}"; do
    for r in $(seq 1 "$REPS"); do
      if ya_hecha "$n" "$p" "$r"; then continue; fi
      echo "[$(date '+%H:%M:%S')] N=$n procesos=$p repeticion $r/$REPS ..."
      if salida=$(mpiexec -n "$p" -hosts "$HOSTS" "$BIN" "$n" "$r" 2>>"$LOG_MPI"); then
        linea=$(echo "$salida" | grep "^$n,$p,$r," | tail -n 1)
        if [ -z "$linea" ]; then
          echo "ERROR: el programa no devolvió la línea esperada. Salida: $salida"
          exit 1
        fi
        echo "$linea,$(date '+%Y-%m-%d %H:%M:%S')" >> "$CSV"
        hechas=$((hechas + 1))
        echo "    guardada -> $linea   ($hechas/$total)"
      else
        echo "ERROR: falló mpiexec (revisa $LOG_MPI). Corrige y vuelve a correr el script: sigue desde aquí."
        exit 1
      fi
    done
  done
done

echo "Barrido completo: $hechas de $total corridas en $CSV."
