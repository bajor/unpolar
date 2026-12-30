/// Pure FIPS 180-4 SHA-256 implementation over UTF-8 bytes so Domain targets stay free of
/// platform crypto/IO imports (`PURE-01`, `032`, `080a`).
public enum PureSHA256: Sendable {
    private static let initialHash: [UInt32] = [
        0x6a09_e667, 0xbb67_ae85, 0x3c6e_f372, 0xa54f_f53a,
        0x510e_527f, 0x9b05_688c, 0x1f83_d9ab, 0x5be0_cd19,
    ]

    private static let roundConstants: [UInt32] = [
        0x428a_2f98, 0x7137_4491, 0xb5c0_fbcf, 0xe9b5_dba5, 0x3956_c25b, 0x59f1_11f1, 0x923f_82a4,
        0xab1c_5ed5,
        0xd807_aa98, 0x1283_5b01, 0x2431_85be, 0x550c_7dc3, 0x72be_5d74, 0x80de_b1fe, 0x9bdc_06a7,
        0xc19b_f174,
        0xe49b_69c1, 0xefbe_4786, 0x0fc1_9dc6, 0x240c_a1cc, 0x2de9_2c6f, 0x4a74_84aa, 0x5cb0_a9dc,
        0x76f9_88da,
        0x983e_5152, 0xa831_c66d, 0xb003_27c8, 0xbf59_7fc7, 0xc6e0_0bf3, 0xd5a7_9147, 0x06ca_6351,
        0x1429_2967,
        0x27b7_0a85, 0x2e1b_2138, 0x4d2c_6dfc, 0x5338_0d13, 0x650a_7354, 0x766a_0abb, 0x81c2_c92e,
        0x9272_2c85,
        0xa2bf_e8a1, 0xa81a_664b, 0xc24b_8b70, 0xc76c_51a3, 0xd192_e819, 0xd699_0624, 0xf40e_3585,
        0x106a_a070,
        0x19a4_c116, 0x1e37_6c08, 0x2748_774c, 0x34b0_bcb5, 0x391c_0cb3, 0x4ed8_aa4a, 0x5b9c_ca4f,
        0x682e_6ff3,
        0x748f_82ee, 0x78a5_636f, 0x84c8_7814, 0x8cc7_0208, 0x90be_fffa, 0xa450_6ceb, 0xbef9_a3f7,
        0xc671_78f2,
    ]

    private static let hexCharacters: [Character] = Array("0123456789abcdef")

    public static func digestHex(_ input: [UInt8]) -> String {
        let padded = padMessage(input)
        var state = initialHash
        var offset = 0
        while offset < padded.count {
            state = compressBlock(padded, offset: offset, state: state)
            offset += 64
        }
        var hex = ""
        hex.reserveCapacity(64)
        for word in state {
            for shift in stride(from: 28, through: 0, by: -4) {
                hex.append(hexCharacters[Int((word >> shift) & 0x0f)])
            }
        }
        return hex
    }

    public static func digest(_ input: [UInt8]) -> SHA256Digest {
        do {
            return try SHA256Digest(digestHex(input), field: "sha256")
        } catch {
            preconditionFailure("PureSHA256 always produces a 64-character lowercase hex digest.")
        }
    }

    private static func padMessage(_ input: [UInt8]) -> [UInt8] {
        let bitLength = UInt64(input.count) &* 8
        var padded = input
        padded.append(0x80)
        while padded.count % 64 != 56 {
            padded.append(0x00)
        }
        for shift in stride(from: 56, through: 0, by: -8) {
            padded.append(UInt8(truncatingIfNeeded: bitLength >> shift))
        }
        return padded
    }

    private static func compressBlock(_ bytes: [UInt8], offset: Int, state: [UInt32]) -> [UInt32] {
        var schedule = [UInt32](repeating: 0, count: 64)
        for idx in 0..<16 {
            let base = offset + idx * 4
            schedule[idx] =
                (UInt32(bytes[base]) << 24)
                | (UInt32(bytes[base + 1]) << 16)
                | (UInt32(bytes[base + 2]) << 8)
                | UInt32(bytes[base + 3])
        }
        for idx in 16..<64 {
            let sigma0 =
                rotateRight(schedule[idx - 15], 7) ^ rotateRight(schedule[idx - 15], 18)
                ^ (schedule[idx - 15] >> 3)
            let sigma1 =
                rotateRight(schedule[idx - 2], 17) ^ rotateRight(schedule[idx - 2], 19)
                ^ (schedule[idx - 2] >> 10)
            schedule[idx] = schedule[idx - 16] &+ sigma0 &+ schedule[idx - 7] &+ sigma1
        }
        var regA = state[0]
        var regB = state[1]
        var regC = state[2]
        var regD = state[3]
        var regE = state[4]
        var regF = state[5]
        var regG = state[6]
        var regH = state[7]
        for idx in 0..<64 {
            let sum1 = rotateRight(regE, 6) ^ rotateRight(regE, 11) ^ rotateRight(regE, 25)
            let choice = (regE & regF) ^ (~regE & regG)
            let temp1 = regH &+ sum1 &+ choice &+ roundConstants[idx] &+ schedule[idx]
            let sum0 = rotateRight(regA, 2) ^ rotateRight(regA, 13) ^ rotateRight(regA, 22)
            let maj = (regA & regB) ^ (regA & regC) ^ (regB & regC)
            let temp2 = sum0 &+ maj
            regH = regG
            regG = regF
            regF = regE
            regE = regD &+ temp1
            regD = regC
            regC = regB
            regB = regA
            regA = temp1 &+ temp2
        }
        return [
            state[0] &+ regA, state[1] &+ regB, state[2] &+ regC, state[3] &+ regD,
            state[4] &+ regE, state[5] &+ regF, state[6] &+ regG, state[7] &+ regH,
        ]
    }

    private static func rotateRight(_ value: UInt32, _ bits: UInt32) -> UInt32 {
        (value >> bits) | (value << (32 - bits))
    }
}
