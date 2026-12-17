// Minimal substitutes for services used by the exact functions in the patched checkout.
#include <algorithm>
#include <cassert>
#include <memory>
#include <vector>

#define CHECK assert
template <typename T> using raw_ptr = T*;
struct PrefService {};
struct PrepopulatedEngine { int id; };
struct TemplateURLData { int prepopulate_id; };
constexpr PrepopulatedEngine google{1}, regional{2};
auto GetPrepopulatedEngines(PrefService&, const std::vector<const PrepopulatedEngine*>& list) {
  std::vector<std::unique_ptr<TemplateURLData>> engines;
  for (auto* engine : list)
    engines.push_back(std::make_unique<TemplateURLData>(engine->id));
  return engines;
}

namespace base::SysInfo {
int processors;
int NumberOfProcessors() { return processors; }
}
struct NavigatorConcurrentHardware { unsigned hardwareConcurrency() const; };
struct WebGLRenderingContextBase {};
struct WebGLDebugRendererInfo { static bool Supported(WebGLRenderingContextBase*); };

// INSERT FUNCTIONS

int main() {
  PrefService prefs;
  assert(GetPrepopulatedFallbackSearch(prefs, {&regional, &google})->prepopulate_id == google.id);
  assert(GetPrepopulatedFallbackSearch(prefs, {&regional})->prepopulate_id == regional.id);
  for (int count : {1, 2, 4, 8, 16}) {
    base::SysInfo::processors = count;
    assert(NavigatorConcurrentHardware().hardwareConcurrency() == std::min(4u, unsigned(count)));
  }
  assert(!WebGLDebugRendererInfo::Supported(nullptr));
}
