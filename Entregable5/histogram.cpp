#include <tbb/parallel_for.h>
#include <tbb/blocked_range.h>
#include <tbb/task_scheduler_init.h>
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <cmath>
#include <mutex>
#include <sstream>
#include <iomanip>
#include <vector>

int main() {
    // Get the default number of threads
    int num_threads = tbb::task_scheduler_init::default_num_threads();
    std::cout << "Default concurrency " << num_threads << std::endl;
    double rango = 10.0;
    int bins = 8;

    auto values = std::vector<double>(10000000);
    double binsRange = rango / bins;

    for (std::size_t i = 0; i < values.size(); i++) {
        values[i] = std::rand() % static_cast<int>(rango);
    }
    /*
    std::cout << "Samples: [";
    for (std::size_t i = 0; i < values.size(); ++i) {
        if (i > 0) std::cout << ", ";
        std::cout << values[i];
    }
    std::cout << "]" << std::endl;
    */
    std::cout << "Bins: " << bins << std::endl;

    auto result = std::vector<int>(bins, 0);
    std::mutex resultMutex;
    std::string binsthresholds = "";

    const auto start = std::chrono::steady_clock::now();
    tbb::parallel_for(
        tbb::blocked_range<int>(0, static_cast<int>(values.size())),
        [&](const tbb::blocked_range<int>& r){
            for (int i=r.begin(); i<r.end(); i++){
                int bin = std::clamp(static_cast<int>(std::floor(values[i] / binsRange)), 0, bins - 1);
                std::lock_guard<std::mutex> lock(resultMutex);
                result[bin]++;
            }
        }
    );
    const auto end = std::chrono::steady_clock::now();
    const std::chrono::duration<double, std::milli> elapsed = end - start;

    int aux = 0;
    auto cHist = std::vector<int>(bins, 0);
    for (int i = 0; i < bins; i++){
        cHist[i] = aux += result[i];
    }
    for (int i = 0; i < bins; i++){
        double start = i * binsRange;
        double end = (i == bins - 1) ? rango : (i + 1) * binsRange;

        std::ostringstream threshold;
        threshold << std::fixed << std::setprecision(1)
                  << start << " - " << end;
        binsthresholds += threshold.str() + "; ";
    }

    std::cout << "So, Bins " << binsthresholds << std::endl;

    std::cout << "Bins Counts: [";
    for (int i = 0; i < bins; i++) {
        if (i > 0) std::cout << ", ";
        std::cout << result[i];
    }
    std::cout << "]" << std::endl;

    std::cout << "Cummulative Histogram: [";
    for (int i = 0; i < bins; i++) {
        if (i > 0) std::cout << ", ";
        std::cout << cHist[i];
    }
    std::cout << "]" << std::endl;
    std::cout << "Parallel histogram time: " << elapsed.count() << " ms" << std::endl;
    return 0;
}
