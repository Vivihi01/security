// Raye Shade sign-in screen (Cybersecurity Edition of Raye Linux).
//
// A small, self-contained SDDM greeter theme: the Raye Shade wallpaper and
// lockup, one account field, a password field and the usual power
// actions. It uses only QtQuick so any SDDM Qt 6 greeter can load it.
// No password is stored, logged or sent anywhere except sddm.login().
import QtQuick

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#050b16"

    property string errorText: ""
    readonly property string lastUser: {
        if (typeof userModel !== "undefined" && userModel.lastUser)
            return String(userModel.lastUser)
        return ""
    }
    readonly property string sessionName: {
        if (typeof sessionModel === "undefined" || sessionModel.count <= 0
                || sessionModel.lastIndex < 0)
            return ""
        return String(sessionModel.data(
            sessionModel.index(sessionModel.lastIndex, 0), Qt.UserRole + 1) || "")
    }

    function signIn() {
        if (userField.text.trim().length === 0) {
            errorText = "Enter your account name."
            userField.forceActiveFocus()
            return
        }
        if (passwordField.text.length === 0) {
            errorText = "Enter your password."
            passwordField.forceActiveFocus()
            return
        }
        errorText = ""
        sddm.login(userField.text.trim(), passwordField.text, sessionModel.lastIndex)
    }

    function reboot() {
        if (typeof sddm !== "undefined")
            sddm.reboot()
    }

    function powerOff() {
        if (typeof sddm !== "undefined")
            sddm.powerOff()
    }

    Component.onCompleted: {
        if (userField.text.length > 0)
            passwordField.forceActiveFocus()
        else
            userField.forceActiveFocus()
    }

    Connections {
        target: typeof sddm !== "undefined" ? sddm : null

        function onLoginSucceeded() {
            passwordField.text = ""
            errorText = ""
        }

        function onLoginFailed() {
            passwordField.text = ""
            errorText = "Sign-in failed. Check the password and try again."
            passwordField.forceActiveFocus()
        }
    }

    // ---- background ----
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#07101f" }
            GradientStop { position: 0.55; color: "#050b16" }
            GradientStop { position: 1.0; color: "#02060e" }
        }
    }

    Image {
        anchors.fill: parent
        source: "file:///usr/share/wallpapers/Raye-Shade/contents/images/1920x1080.png"
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        smooth: true
        opacity: 0.88
    }

    // ---- brand lockup, left ----
    Image {
        id: lockup
        x: 120
        y: Math.round((root.height - height) / 2)
        width: 780
        height: 539
        source: "raye-shade-lockup.png"
        fillMode: Image.PreserveAspectFit
        smooth: true
    }

    // ---- sign-in card, right ----
    Rectangle {
        id: card
        x: 1000
        y: Math.round((root.height - height) / 2)
        width: 660
        height: 650
        radius: 28
        color: "#d90b1526"
        border.width: 1
        border.color: "#3b5378"

        Rectangle {
            x: 1
            y: 1
            width: parent.width - 2
            height: 6
            radius: 3
            color: "#22d3ee"
            opacity: 0.85
        }

        Text {
            x: 56
            y: 54
            text: "Sign in"
            color: "#f0f6ff"
            font.family: "Inter"
            font.pixelSize: 42
            font.weight: Font.DemiBold
        }

        Text {
            x: 56
            y: 110
            text: "Raye Shade \u00b7 Cybersecurity Edition of Raye Linux"
            color: "#67d3ff"
            font.family: "Inter"
            font.pixelSize: 22
        }

        Text {
            x: 56
            y: 190
            text: "Account"
            color: "#a8b8d2"
            font.family: "Inter"
            font.pixelSize: 18
        }

        Rectangle {
            x: 56
            y: 218
            width: card.width - 112
            height: 64
            radius: 12
            color: "#162238"
            border.width: 1
            border.color: userField.activeFocus ? "#67d3ff" : "#2b3d5b"

            TextInput {
                id: userField
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20
                verticalAlignment: TextInput.AlignVCenter
                text: root.lastUser
                color: "#f0f6ff"
                selectionColor: "#1d4ed8"
                selectedTextColor: "#ffffff"
                font.family: "Inter"
                font.pixelSize: 24
                selectByMouse: true
                clip: true
                onAccepted: passwordField.forceActiveFocus()
            }
        }

        Text {
            x: 56
            y: 314
            text: "Password"
            color: "#a8b8d2"
            font.family: "Inter"
            font.pixelSize: 18
        }

        Rectangle {
            x: 56
            y: 342
            width: card.width - 112
            height: 64
            radius: 12
            color: "#162238"
            border.width: 1
            border.color: passwordField.activeFocus ? "#67d3ff" : "#2b3d5b"

            TextInput {
                id: passwordField
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20
                verticalAlignment: TextInput.AlignVCenter
                echoMode: TextInput.Password
                passwordCharacter: "\u2022"
                color: "#f0f6ff"
                selectionColor: "#1d4ed8"
                selectedTextColor: "#ffffff"
                font.family: "Inter"
                font.pixelSize: 24
                selectByMouse: true
                clip: true
                onAccepted: root.signIn()
                onTextChanged: {
                    if (root.errorText.length > 0)
                        root.errorText = ""
                }
            }
        }

        Text {
            x: 56
            y: 430
            width: card.width - 112
            text: root.errorText
            visible: root.errorText.length > 0
            color: "#ff6b8a"
            font.family: "Inter"
            font.pixelSize: 18
            wrapMode: Text.WordWrap
        }

        Rectangle {
            id: signInButton
            x: 56
            y: 496
            width: card.width - 112
            height: 68
            radius: 14
            color: signInMouse.pressed ? "#1d4ed8" : (signInMouse.containsMouse ? "#2563eb" : "#3b82f6")

            Text {
                anchors.centerIn: parent
                text: "Sign in"
                color: "#ffffff"
                font.family: "Inter"
                font.pixelSize: 24
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: signInMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.signIn()
            }
        }

        Text {
            x: 56
            y: 594
            width: card.width - 240
            text: root.sessionName.length > 0 ? "Session: " + root.sessionName : "Default session"
            color: "#a8b8d2"
            elide: Text.ElideRight
            font.family: "Inter"
            font.pixelSize: 16
        }
    }

    // ---- power actions ----
    Row {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: 64
        anchors.bottomMargin: 44
        spacing: 16

        Rectangle {
            width: 132
            height: 48
            radius: 12
            color: restartMouse.containsMouse ? "#1e3354" : "#101d33"
            border.width: 1
            border.color: "#2b3d5b"

            Text {
                anchors.centerIn: parent
                text: "Restart"
                color: "#f0f6ff"
                font.family: "Inter"
                font.pixelSize: 18
            }

            MouseArea {
                id: restartMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.reboot()
            }
        }

        Rectangle {
            width: 156
            height: 48
            radius: 12
            color: powerMouse.containsMouse ? "#1e3354" : "#101d33"
            border.width: 1
            border.color: "#2b3d5b"

            Text {
                anchors.centerIn: parent
                text: "Shut down"
                color: "#f0f6ff"
                font.family: "Inter"
                font.pixelSize: 18
            }

            MouseArea {
                id: powerMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.powerOff()
            }
        }
    }
}
