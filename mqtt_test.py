import paho.mqtt.client as mqtt

BROKER = "172.20.78.117"  # same as publisher
PORT = 1883

def on_connect(client, userdata, flags, rc):
    print("on_connect rc =", rc)

client = mqtt.Client()
client.on_connect = on_connect

print("Trying MQTT connect to", BROKER, PORT)
client.connect(BROKER, PORT, 60)
client.loop_start()

input("If you saw 'on_connect rc = 0', connection is OK. Press Enter to exit...\n")

client.loop_stop()
client.disconnect()
