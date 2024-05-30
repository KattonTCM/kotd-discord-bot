// Grabs any setup information from the .env file
require("dotenv").config();
const TOKEN = process.env.DISCORD_TOKEN;

// Requires the necessary discord.js classes
const {Client, Events, GatewayIntentBits} = require("discord.js");

// Creates new client instance
const client = new Client({intents:[
    GatewayIntentBits.Guilds,
    GatewayIntentBits.GuildMessages,
    GatewayIntentBits.MessageContent,
    GatewayIntentBits.GuildEmojisAndStickers,
    GatewayIntentBits.GuildMessageReactions,
]});

// When the client is ready, run this code (only once).
client.once(Events.ClientReady, readyClient => {
	console.log(`Ready! Logged in as ${readyClient.user.tag}`);
});

// Log in to Discord with your client's token
client.login(TOKEN);