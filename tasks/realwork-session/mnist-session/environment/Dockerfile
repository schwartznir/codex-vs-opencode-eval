FROM realwork-ml:1
# 2-CPU container: one BLAS/OpenMP thread per process, so parallel runs do not oversubscribe the CPUs
ENV OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
