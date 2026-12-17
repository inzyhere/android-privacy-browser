// Isolate the two production import bridges from Android and disk-backed services.
#include <cassert>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

struct JNIEnv {};
using jobject = int;
struct Profile {
  bool private_mode = false, history_enabled = true;
  bool IsOffTheRecord() { return private_mode; }
};
struct GURL {
  std::string spec;
  explicit GURL(std::string url) : spec(std::move(url)) {}
  bool is_valid() const { return !spec.empty(); }
  bool SchemeIsHTTPOrHTTPS() const { return spec.starts_with("https://"); }
  bool has_username() const { return spec.find('@') != std::string::npos; }
  bool has_password() const { return false; }
};
namespace base {
namespace android {
template<class T> struct JavaRef { std::string site; };
}
struct Time { static int64_t Now() { return 1000; } };
int Days(int n) { return n; }
std::u16string UTF8ToUTF16(const std::string& title) { return {title.begin(), title.end()}; }
}
int64_t TimeFromJavaMs(int64_t t) { return t; }

enum class Store { kUnset, kProfileStore };
struct PasswordForm {
  enum class Type { kImported };
  GURL url;
  std::string signon_realm;
  Store in_store = Store::kUnset;
};
PasswordForm ConvertJavaObjectToPasswordForm(JNIEnv*,const base::android::JavaRef<jobject>& item) {
  return {GURL(item.site), item.site};
}
namespace password_manager {
struct CredentialUIEntry {
  PasswordForm form;
  explicit CredentialUIEntry(PasswordForm value) : form(std::move(value)) {}
  std::string GetFirstSignonRealm() const { return form.signon_realm; }
};
}
struct Presenter {
  bool waiting = false;
  bool IsWaitingForPasswordStore() const { return waiting; }
  std::vector<password_manager::CredentialUIEntry> GetBlockedSites() {
    return {password_manager::CredentialUIEntry({GURL("https://no.test"), "https://no.test"})};
  }
  bool AddCredential(const password_manager::CredentialUIEntry& item, PasswordForm::Type type) {
    assert(type == PasswordForm::Type::kImported && item.form.in_store == Store::kProfileStore);
    return item.form.signon_realm != "https://existing.test";
  }
};
struct PasswordStoreBridge {
  bool LocalImportReady(JNIEnv*) const;
  bool ImportIntoLocalProfile(JNIEnv*, const base::android::JavaRef<jobject>&);
  Profile* profile_;
  bool profile_store_ = true;
  Presenter saved_passwords_presenter_;
};
enum class ServiceAccessType { IMPLICIT_ACCESS };
namespace history {
enum VisitSource { SOURCE_OS_MIGRATION_IMPORTED };
struct URLRow {
  explicit URLRow(const GURL&) {}
  void set_title(const std::u16string&) {}
  void set_visit_count(int n) { assert(n == 1); }
  void set_typed_count(int n) { assert(n == 0); }
  void set_hidden(bool hidden) { assert(!hidden); }
  void set_last_visit(int64_t time) { assert(time <= 1000 && time >= 910); }
};
using URLRows = std::vector<URLRow>;
}
struct HistoryServiceFactory {
  static HistoryServiceFactory* GetForProfile(Profile* p, ServiceAccessType) {
    static HistoryServiceFactory service;
    return p->history_enabled ? &service : nullptr;
  }
  void AddPagesWithDetails(const history::URLRows& rows, history::VisitSource) {
    assert(rows.size() == 1);
  }
};

// INSERT FUNCTIONS

int main() {
  Profile profile;
  PasswordStoreBridge bridge{&profile, true, {}};
  auto login = [&](std::string site) { return bridge.ImportIntoLocalProfile(nullptr, {site}); };
  assert(login("https://ok.test"));
  assert(!login("https://no.test"));
  assert(!login("https://existing.test"));
  assert(!login("https://user@ok.test"));
  bridge.saved_passwords_presenter_.waiting = true;
  assert(!login("https://ok.test"));
  bridge.saved_passwords_presenter_.waiting = false;
  auto history = [&]() {
    return JNI_BrowsingHistoryBridge_ImportVisits(nullptr, &profile,
      {"https://ok.test", "https://old.test", "file:///private", "https://future.test"},
      {"ok", "old", "bad", "later"}, {950, 200, 970, 1050});
  };
  assert(history() == 1);
  assert(JNI_BrowsingHistoryBridge_ImportVisits(nullptr, &profile, {"https://ok.test"}, {}, {}) == 0);
  profile.history_enabled = false;
  assert(history() == 0);
  profile.history_enabled = true;
  profile.private_mode = true;
  assert(history() == 0 && !login("https://ok.test"));
}
