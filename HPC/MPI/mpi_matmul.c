/*
 * mpi_matmul.c
 * Multiplicación de matrices cuadradas de enteros con MPI (memoria distribuida).
 *
 * Reparto por bloques de filas:
 *   1. El proceso 0 genera A y B con semilla fija (42) y valores en [0, 471],
 *      igual que en el caso de estudio CE02 (OpenMP), para poder comparar.
 *   2. MPI_Bcast envía B completa a todos los procesos.
 *   3. MPI_Scatterv reparte bloques contiguos de filas de A.
 *   4. Cada proceso calcula su bloque de filas de C con el mismo kernel i-j-k de CE02.
 *   5. MPI_Gatherv junta los bloques de C en el proceso 0.
 *
 * Una ejecución = una repetición. El proceso 0 imprime UNA línea CSV en stdout:
 *   n,procesos,repeticion,tiempo_total_s,tiempo_calculo_s,tiempo_comunicacion_s,checksum
 *   - tiempo_total: desde antes del Bcast hasta después del Gatherv.
 *   - tiempo_calculo: el máximo, entre todos los procesos, del producto local.
 *   - tiempo_comunicacion: total - calculo (envío de datos y espera).
 *   - checksum: suma de todos los elementos de C; debe ser igual para cualquier
 *     número de procesos con el mismo N (verifica que el resultado es correcto).
 * Por stderr imprime en qué nodo quedó cada proceso.
 *
 * Compilar: mpicc -O2 -Wall -o mpi_matmul mpi_matmul.c
 * Ejecutar: mpiexec -n 4 -hosts head,wn1,wn2,wn3 ./mpi_matmul 2000 1
 */
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int *alloc_ints(size_t count) {
  int *p = malloc(count * sizeof(int));
  if (!p && count > 0) {
    fprintf(stderr, "Sin memoria para %zu enteros\n", count);
    MPI_Abort(MPI_COMM_WORLD, 1);
  }
  return p;
}

int main(int argc, char *argv[]) {
  MPI_Init(&argc, &argv);

  int rank, nprocs;
  MPI_Comm_rank(MPI_COMM_WORLD, &rank);
  MPI_Comm_size(MPI_COMM_WORLD, &nprocs);

  if (argc < 2) {
    if (rank == 0) fprintf(stderr, "Uso: %s N [repeticion]\n", argv[0]);
    MPI_Finalize();
    return 1;
  }
  int n   = atoi(argv[1]);
  int rep = (argc > 2) ? atoi(argv[2]) : 1;
  if (n <= 0 || n < nprocs) {
    if (rank == 0) fprintf(stderr, "N debe ser positivo y >= numero de procesos\n");
    MPI_Finalize();
    return 1;
  }

  /* Dónde quedó cada proceso (para documentar el reparto entre nodos) */
  char name[MPI_MAX_PROCESSOR_NAME];
  int name_len;
  memset(name, 0, sizeof(name));
  MPI_Get_processor_name(name, &name_len);
  char *names = NULL;
  if (rank == 0) names = malloc((size_t)nprocs * MPI_MAX_PROCESSOR_NAME);
  MPI_Gather(name, MPI_MAX_PROCESSOR_NAME, MPI_CHAR,
             names, MPI_MAX_PROCESSOR_NAME, MPI_CHAR, 0, MPI_COMM_WORLD);
  if (rank == 0) {
    fprintf(stderr, "N=%d procesos=%d rep=%d reparto:", n, nprocs, rep);
    for (int p = 0; p < nprocs; p++)
      fprintf(stderr, " %d@%s", p, names + (size_t)p * MPI_MAX_PROCESSOR_NAME);
    fprintf(stderr, "\n");
    free(names);
  }

  /* Bloques de filas: los primeros (n % nprocs) procesos llevan una fila más */
  int *counts = malloc((size_t)nprocs * sizeof(int));
  int *displs = malloc((size_t)nprocs * sizeof(int));
  int base = n / nprocs, rem = n % nprocs, offset = 0;
  for (int p = 0; p < nprocs; p++) {
    int rows = base + (p < rem ? 1 : 0);
    counts[p] = rows * n;
    displs[p] = offset;
    offset += rows * n;
  }
  int my_rows = counts[rank] / n;

  int *B = alloc_ints((size_t)n * n);
  int *A = NULL, *C = NULL, *A_loc = NULL, *C_loc = NULL;

  if (rank == 0) {
    A = alloc_ints((size_t)n * n);
    C = alloc_ints((size_t)n * n);
    srand(42);                                   /* mismas matrices siempre */
    for (size_t i = 0; i < (size_t)n * n; i++) A[i] = rand() % 472;
    for (size_t i = 0; i < (size_t)n * n; i++) B[i] = rand() % 472;
  } else {
    A_loc = alloc_ints((size_t)my_rows * n);
    C_loc = alloc_ints((size_t)my_rows * n);
  }

  MPI_Barrier(MPI_COMM_WORLD);
  double t0 = MPI_Wtime();

  /* Comunicación de entrada: B a todos, un bloque de filas de A a cada uno.
     El proceso 0 trabaja directamente sobre su parte de A y C (MPI_IN_PLACE). */
  MPI_Bcast(B, n * n, MPI_INT, 0, MPI_COMM_WORLD);
  if (rank == 0)
    MPI_Scatterv(A, counts, displs, MPI_INT,
                 MPI_IN_PLACE, counts[0], MPI_INT, 0, MPI_COMM_WORLD);
  else
    MPI_Scatterv(NULL, counts, displs, MPI_INT,
                 A_loc, counts[rank], MPI_INT, 0, MPI_COMM_WORLD);

  const int *a = (rank == 0) ? A : A_loc;   /* el bloque del proceso 0 empieza en 0 */
  int *c       = (rank == 0) ? C : C_loc;

  /* Producto local: mismo kernel i-j-k de CE02 */
  double tc0 = MPI_Wtime();
  for (int i = 0; i < my_rows; i++) {
    for (int j = 0; j < n; j++) {
      long long sum = 0;                     /* long long: evita desbordar int */
      for (int k = 0; k < n; k++)
        sum += (long long)a[(size_t)i * n + k] * B[(size_t)k * n + j];
      c[(size_t)i * n + j] = (int)sum;
    }
  }
  double t_calc = MPI_Wtime() - tc0;

  /* Comunicación de salida: cada bloque de C vuelve al proceso 0 */
  if (rank == 0)
    MPI_Gatherv(MPI_IN_PLACE, counts[0], MPI_INT,
                C, counts, displs, MPI_INT, 0, MPI_COMM_WORLD);
  else
    MPI_Gatherv(C_loc, counts[rank], MPI_INT,
                NULL, counts, displs, MPI_INT, 0, MPI_COMM_WORLD);

  double t_total = MPI_Wtime() - t0;

  double t_calc_max;
  MPI_Reduce(&t_calc, &t_calc_max, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);

  if (rank == 0) {
    long long checksum = 0;
    for (size_t i = 0; i < (size_t)n * n; i++) checksum += C[i];
    printf("%d,%d,%d,%.6f,%.6f,%.6f,%lld\n",
           n, nprocs, rep, t_total, t_calc_max, t_total - t_calc_max, checksum);
    fflush(stdout);
  }

  free(A); free(C); free(A_loc); free(C_loc); free(B);
  free(counts); free(displs);
  MPI_Finalize();
  return 0;
}
