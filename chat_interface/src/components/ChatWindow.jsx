import {useState, useEffect} from "react";

const API_URL = "http://127.0.0.1:8000"

function ChatWindow(){
    const [messages, setMessages] = useState([])
    const [loading, setLoading] = useState(false)
    const [input, setInput] = useState("")

    const [thread_id] = useState(()=>{
        let thread_id = localStorage.getItem("thread_id")
        if(!thread_id){
            thread_id = crypto.randomUUID()
            thread_id = localStorage.setItem("thread_id", thread_id)
        }
        
        return thread_id;
    })
    
    useEffect(()=>{
        async function load_messages(){
            const response = await fetch(`${API_URL}/threads/${thread_id}/messages`)

            if(!response.ok){
                throw new Error("Failed to fetch response")
            }

            const data = await response.json()

            setMessages(data.messages.map((msg)=>({
                role: msg.role === "assistant" ? "AI" : msg.role,
                content: msg.content 
            })));
        }

        load_messages()
    }, [thread_id])


    async function sendMessage(e) {
        e.preventDefault();

        const message = input.trim();

        if(!message || loading) return;

        setInput("")
        setLoading(true)

        setMessages((prev)=>[
            ...prev,
           {"role": "user", "content": message},
           {"role": "AI", "content": ""}
        ])     

        //console.log(messages)

        try{
            console.log(message)
            console.log(thread_id)
            const response = await fetch(`${API_URL}/chat/`, {
                method: "POST",
                headers: {
                    "content-type": "application/json"
                },
                body: JSON.stringify({
                    message,
                    thread_id
                })

            });

            if(!response.ok){
                throw new Error(`HTTP error: ${response.status}`)
            }
            if(!response.body){
                throw new Error("Resposne body is not Repeatable")
            }

            const reader = response.body.getReader()
            const decoder = new TextDecoder()



            let buffer = "";

            while(true){
                const {value,done} = await reader.read()
                
                if(done) break;

                buffer += decoder.decode(value,{stream:true})

                const events = buffer.split("\n\n")
                buffer = events.pop() ?? "";

                for(const event of events){
                    const dataline = event.split("\n").find((line)=> line.startsWith("data:"));

                    if(!dataline) continue;

                    const data = JSON.parse(dataline.slice(5).trim())

                    if(data.type === "token"){
                        setMessages((prev)=>{
                            const updated = [...prev]
                            const lastmessage = updated[updated.length - 1]

                            updated[updated.length - 1] = {
                                ...lastmessage, 
                                content: lastmessage.content + data.content
                            }

                            return updated;
                        })
                        console.log(messages)
                    }
                    if(data.type === "error"){
                        throw new Error(data.content)
                    }
                }


            }

        }catch(error){
            console.error(error)
        }finally{
            setLoading(false)
        }
    }

    return (
        <div className="chat-container">
            <div className="messages">
                {messages.map((msg, index)=>{
                    return (<div key = {index} className= {`message ${msg.role}`}>
                            <strong>{msg.role === "user" ? "you" : "AI"}</strong>
                            <p>{msg.content}</p>
                            </div>)
                })}

                {loading && <p>Assistant is thinking ...</p>}
            </div>

            <form onSubmit={sendMessage}>
                <input value = {input}
                    onChange={(e)=>{setInput(e.target.value)}}
                    placeholder="Ask Something..."
                    disabled = {loading}
                />
                <button type = "submit" disabled = {loading || !input.trim()}>send</button>
            </form>
        </div>
    )

}
export default ChatWindow;