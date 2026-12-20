#include "system_auth.hpp"
#include <dlfcn.h>
#include <pwd.h>
#include <unistd.h>
#include <cstdlib>
#include <cstring>
#include <stdexcept>
#include <memory>
#include <openssl/crypto.h>

// Linux-PAM: используем библиотеку ОС, а не копию в поставке программы.
#if __has_include(<security/pam_appl.h>)
#include <security/pam_appl.h>
#else
// Стабильный прикладной ABI Linux-PAM при отсутствии заголовков.
struct pam_handle;
using pam_handle_t = pam_handle;
struct pam_message { int msg_style; const char* msg; };
struct pam_response { char* resp; int resp_retcode; };
struct pam_conv {
    int (*conv)(int, const pam_message**, pam_response**, void*);
    void* appdata_ptr;
};
constexpr int PAM_SUCCESS = 0, PAM_CONV_ERR = 19;
constexpr int PAM_PROMPT_ECHO_OFF = 1, PAM_PROMPT_ECHO_ON = 2;
constexpr int PAM_ERROR_MSG = 3, PAM_TEXT_INFO = 4;
constexpr int PAM_DISALLOW_NULL_AUTHTOK = 0x0001, PAM_USER = 2;
#endif

namespace {
struct Credentials { const std::string& user; const std::string& password; };
int converse(int count, const pam_message** messages, pam_response** replies, void* context) {
    if (count < 1 || count > 32 || !messages || !replies || !context) return PAM_CONV_ERR;
    auto& creds = *static_cast<Credentials*>(context);
    auto* response = static_cast<pam_response*>(calloc(count, sizeof(pam_response)));
    if (!response) return PAM_CONV_ERR;
    for (int i=0; i<count; ++i) {
        if (!messages[i]) goto fail;
        switch (messages[i]->msg_style) {
            case PAM_PROMPT_ECHO_OFF: response[i].resp = strdup(creds.password.c_str()); break;
            case PAM_PROMPT_ECHO_ON: response[i].resp = strdup(creds.user.c_str()); break;
            case PAM_ERROR_MSG: case PAM_TEXT_INFO: continue;
            default: goto fail;
        }
        if (!response[i].resp) goto fail;
    }
    *replies = response;
    return PAM_SUCCESS;
fail:
    for (int i=0; i<count; ++i) {
        if (response[i].resp) {
            OPENSSL_cleanse(response[i].resp, strlen(response[i].resp));
            free(response[i].resp);
        }
    }
    free(response);
    return PAM_CONV_ERR;
}
}

bool confirmSystemUser(const std::string& password) {
    if (password.empty() || password.size() > 4096) return false;
    const auto* account = getpwuid(getuid());
    if (!account || !account->pw_name) return false;
    const std::string username(account->pw_name);
    std::unique_ptr<void, int(*)(void*)> lib(dlopen("libpam.so.0", RTLD_NOW | RTLD_LOCAL), dlclose);
    if (!lib) throw std::runtime_error("В этой системе недоступна Linux-PAM. Обратитесь к администратору.");
    using Start = int(*)(const char*, const char*, const pam_conv*, pam_handle_t**);
    using Action = int(*)(pam_handle_t*, int);
    using GetItem = int(*)(const pam_handle_t*, int, const void**);
    auto start = reinterpret_cast<Start>(dlsym(lib.get(),"pam_start"));
    auto authenticate = reinterpret_cast<Action>(dlsym(lib.get(),"pam_authenticate"));
    auto accountValid = reinterpret_cast<Action>(dlsym(lib.get(),"pam_acct_mgmt"));
    auto end = reinterpret_cast<Action>(dlsym(lib.get(),"pam_end"));
    auto getItem = reinterpret_cast<GetItem>(dlsym(lib.get(),"pam_get_item"));
    if (!start || !authenticate || !accountValid || !end || !getItem)
        throw std::runtime_error("Не удалось загрузить Linux-PAM");
    Credentials creds{username,password};
    pam_conv conv{converse,&creds};
    pam_handle_t* handle = nullptr;
    int result = start("login",username.c_str(),&conv,&handle);
    if (result != PAM_SUCCESS) return false;
    result = authenticate(handle,PAM_DISALLOW_NULL_AUTHTOK);
    if (result == PAM_SUCCESS) result = accountValid(handle,PAM_DISALLOW_NULL_AUTHTOK);
    const void* authenticated = nullptr;
    const bool valid = result == PAM_SUCCESS &&
        getItem(handle,PAM_USER,&authenticated) == PAM_SUCCESS &&
        authenticated && username == static_cast<const char*>(authenticated);
    const auto finished = end(handle,result);
    return valid && finished == PAM_SUCCESS;
}
