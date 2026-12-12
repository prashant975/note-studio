import AppKit
import Foundation
import Darwin

// launch.py prints this line, then the address, once the page answers.
let readyMark = "NOTESTUDIO_READY|"
// The page a click opens: the same one launch.py opens.
let reopenPage = "/signin"

final class AppDelegate: NSObject, NSApplicationDelegate {
    var server: Process?
    var quitting = false
    var output: FileHandle?
    // The running page's address. Main queue only.
    var address: String?
    // Worker output not yet searched for the ready line. Reader queue only.
    var unread = Data()
    var heardReady = false

    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let item = NSMenuItem()
        menu.addItem(item)
        let appMenu = NSMenu()
        appMenu.addItem(withTitle: "Quit " + (Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as? String ?? "Studio"),
                        action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        item.submenu = appMenu
        NSApp.mainMenu = menu
        guard let resources = Bundle.main.resourceURL else { NSApp.terminate(nil); return }
        let process = Process()
        process.executableURL = resources.appendingPathComponent("runtime/bin/python3.13")
        process.arguments = [resources.appendingPathComponent("bootstrap.py").path]
        var environment = ProcessInfo.processInfo.environment
        environment["PYTHONPATH"] = resources.appendingPathComponent("libs").path + ":" + resources.appendingPathComponent("source").path
        process.environment = environment
        process.currentDirectoryURL = resources
        do {
            let folder = FileManager.default.homeDirectoryForCurrentUser
                .appendingPathComponent("Library/Logs")
                .appendingPathComponent(Bundle.main.bundleIdentifier ?? "PWStudio")
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
            let log = folder.appendingPathComponent("studio.log")
            // Appending: the worker's errors and this launcher both write here.
            let descriptor = open(log.path, O_WRONLY | O_APPEND | O_CREAT, 0o644)
            guard descriptor >= 0 else { throw CocoaError(.fileWriteNoPermission, userInfo: [NSFilePathErrorKey: log.path]) }
            output = FileHandle(fileDescriptor: descriptor, closeOnDealloc: true)
            // The worker's printed lines pass through here on their way to the
            // log, so the launcher learns the address a Dock click should open.
            let printed = Pipe()
            printed.fileHandleForReading.readabilityHandler = { [weak self] handle in
                let data = handle.availableData
                if data.isEmpty { handle.readabilityHandler = nil; return }
                self?.output?.write(data)
                self?.listen(data)
            }
            process.standardOutput = printed
            process.standardError = output
            // The worker has finished saving and exited. End this wrapper
            // directly: AppKit's terminateLater loop can strand a windowless
            // launcher after SIGTERM or an updater-requested worker exit.
            process.terminationHandler = { _ in
                Darwin.exit(0)
            }
            server = process
            try process.run()
        } catch {
            let alert = NSAlert()
            alert.messageText = "The application could not start."
            alert.informativeText = error.localizedDescription
            alert.runModal()
            NSApp.terminate(nil)
        }
    }

    func listen(_ data: Data) {
        guard !heardReady else { return }
        unread.append(data)
        let text = String(decoding: unread, as: UTF8.self)
        if let mark = text.range(of: readyMark),
           let end = text[mark.upperBound...].firstIndex(where: { $0.isNewline }) {
            let found = text[mark.upperBound..<end].trimmingCharacters(in: .whitespaces)
            heardReady = true
            unread = Data()
            DispatchQueue.main.async { self.address = found }
        } else if unread.count > 8192 {
            unread = Data(unread.suffix(1024))
        }
    }

    // A click on the Dock icon, in Finder or in Launchpad while the app runs.
    // The app has no window of its own: its page lives in the browser. So the
    // click opens the page again, or the click would do nothing once that tab
    // was closed. While starting, the worker opens the page itself when ready.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        guard let address = address, let page = URL(string: address + reopenPage) else { return false }
        output?.write(Data("Opened again from the Dock: \(page.absoluteString)\n".utf8))
        NSWorkspace.shared.open(page)
        return false
    }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        guard let process = server, process.isRunning else { return .terminateNow }
        quitting = true
        process.terminate()
        return .terminateLater
    }
}

let application = NSApplication.shared
let delegate = AppDelegate()
application.delegate = delegate
application.setActivationPolicy(.regular)
let signalSources = [SIGTERM, SIGINT].map { number -> DispatchSourceSignal in
    signal(number, SIG_IGN)
    let source = DispatchSource.makeSignalSource(signal: number, queue: .main)
    source.setEventHandler { NSApp.terminate(nil) }
    source.resume()
    return source
}
application.run()
