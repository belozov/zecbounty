// Write-only helper for newly created ZecBounty Testnet wallets.
// Passwords and recovery phrases arrive through a private pipe, never argv.
#import <Foundation/Foundation.h>
#import <Security/Security.h>

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 4) return 2;
        NSString *role = [NSString stringWithUTF8String:argv[1]];
        NSString *kind = [NSString stringWithUTF8String:argv[2]];
        NSString *batch = [NSString stringWithUTF8String:argv[3]];
        if (![@[@"sponsor", @"treasury", @"service", @"developer"] containsObject:role] ||
            ![@[@"Password", @"Recovery"] containsObject:kind]) return 2;
        NSString *title = [NSString stringWithFormat:@"ZecBounty Testnet - %@ - %@ (%@)", role, kind, batch];
        NSData *data = [NSFileHandle.fileHandleWithStandardInput readDataToEndOfFile];
        if (data.length < 12 || data.length > 512) return 2;
        // A local keychain item with no applications trusted to read silently.
        SecAccessRef access = NULL;
        OSStatus status = SecAccessCreate((__bridge CFStringRef)title,
                                          (__bridge CFArrayRef)@[], &access);
        if (status == errSecSuccess) {
            NSDictionary *item = @{
                (__bridge id)kSecClass: (__bridge id)kSecClassGenericPassword,
                (__bridge id)kSecAttrLabel: title,
                (__bridge id)kSecAttrAccount: role,
                (__bridge id)kSecAttrService: title,
                (__bridge id)kSecAttrAccess: (__bridge id)access,
                (__bridge id)kSecValueData: data
            };
            status = SecItemAdd((__bridge CFDictionaryRef)item, NULL);
            CFRelease(access);
        }
        if (status != errSecSuccess) {
            fprintf(stderr, "Keychain status %d\n", (int)status);
            return 1;
        }
        return 0;
    }
}
